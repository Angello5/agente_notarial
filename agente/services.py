import io
import json
import os
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path

from django.conf import settings

from adaptadores import extraccion
from agente import cotejo


# Cada .md de prompt/ es una «skill»: añadir una es soltar un archivo.
PROMPT = Path(__file__).parent / "prompt"
ACTOS = Path(__file__).parent / "actos"
_cupo = threading.BoundedSemaphore(settings.AGENTE_SIMULTANEAS)


def _archivo_tamano(archivo):
    tamano = getattr(archivo, "size", None)
    if isinstance(tamano, int):
        return tamano
    try:
        return Path(archivo).stat().st_size
    except (OSError, TypeError):
        pass
    try:
        return os.fstat(archivo.fileno()).st_size
    except (AttributeError, OSError, ValueError):
        return None


def _archivo_prefijo(archivo, limite=16):
    if hasattr(archivo, "read"):
        posicion = archivo.tell() if hasattr(archivo, "tell") else None
        prefijo = archivo.read(limite)
        if posicion is not None and hasattr(archivo, "seek"):
            archivo.seek(posicion)
        return prefijo
    if hasattr(archivo, "chunks"):
        return next(archivo.chunks(), b"")[:limite]
    return Path(archivo).read_bytes()[:limite]


def _archivo_bytes(archivo):
    if hasattr(archivo, "chunks"):
        return b"".join(archivo.chunks())
    if hasattr(archivo, "read"):
        posicion = archivo.tell() if hasattr(archivo, "tell") else None
        contenido = archivo.read()
        if posicion is not None and hasattr(archivo, "seek"):
            archivo.seek(posicion)
        return contenido
    return Path(archivo).read_bytes()


def validar_archivo(archivo):
    """Valida extensión, tamaño y firma sin escribir el temporal."""
    nombre = getattr(archivo, "name", str(archivo))
    extension = Path(nombre).suffix.lower()
    if extension not in extraccion.DOCS:
        raise ValueError("Formato de archivo no admitido.")
    tamano = _archivo_tamano(archivo)
    if tamano is not None and tamano > settings.MAX_ARCHIVO:
        raise ValueError("El archivo supera el tamaño máximo permitido.")
    extensiones_zip = {".docx", ".xlsx", ".odt", ".wordml"}
    contenido = (
        _archivo_bytes(archivo)
        if extension in extensiones_zip
        else _archivo_prefijo(archivo)
    )
    if not contenido or (tamano is not None and tamano == 0):
        raise ValueError("El archivo está vacío.")
    if len(contenido) > settings.MAX_ARCHIVO:
        raise ValueError("El archivo supera el tamaño máximo permitido.")
    if extension == ".pdf" and not contenido.startswith(b"%PDF-"):
        raise ValueError("El contenido del archivo no coincide con su formato.")
    if extension in extensiones_zip and not zipfile.is_zipfile(io.BytesIO(contenido)):
        raise ValueError("El contenido del archivo no coincide con su formato.")
    firmas = {
        ".jpg": (b"\xff\xd8\xff",),
        ".jpeg": (b"\xff\xd8\xff",),
        ".png": (b"\x89PNG\r\n\x1a\n",),
        ".gif": (b"GIF87a", b"GIF89a"),
        ".bmp": (b"BM",),
        ".tif": (b"II*\x00", b"MM\x00*"),
        ".tiff": (b"II*\x00", b"MM\x00*"),
        ".webp": (b"RIFF",),
        ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
        ".rtf": (b"{\\rtf",),
    }
    # El celular o el escáner guarda a veces un JPEG como .png; el OCR lee
    # el contenido, así que una imagen vale con la firma de cualquier imagen.
    imagenes = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp")
    validas = (
        tuple(firma for formato in imagenes for firma in firmas[formato])
        if extension in imagenes
        else firmas.get(extension)
    )
    if validas and not contenido.startswith(validas):
        raise ValueError("El contenido del archivo no coincide con su formato.")
    return contenido


class AgenteError(Exception):
    """Mensaje apto para mostrar al usuario; nunca lleva contenido de documentos."""


def prompt_sistema():
    return "\n\n".join(
        p.read_text(encoding="utf-8") for p in sorted(PROMPT.glob("*.md"))
    )


MIN_CARACTERES_PAGINA = 200  # menos que esto por página sugiere un escaneo sin leer


def leer_adjunto(archivo):
    """Texto de un archivo adjunto y, si se leyó casi vacío, un aviso. El archivo es
    temporal: se escribe, se lee con el extractor del ERP y se borra siempre; nada
    queda en disco ni en la base."""
    if archivo.size > settings.AGENTE_MAX_ADJUNTO:
        raise AgenteError("El archivo supera los 10 MB permitidos.")
    try:
        validar_archivo(archivo)  # solo valida; devuelve apenas el prefijo de la firma
    except ValueError as e:
        raise AgenteError(str(e)) from None
    archivo.seek(0)
    contenido = archivo.read()
    with tempfile.TemporaryDirectory() as tmp:
        # La extensión sale de la lista fija, nunca del nombre que envió el usuario.
        sufijo = next(
            (e for e in extraccion.DOCS if e == Path(archivo.name).suffix.lower()), ""
        )
        ruta = Path(tmp) / f"adjunto{sufijo}"
        ruta.write_bytes(contenido)
        try:
            informe = extraccion.leer_con_calidad(
                ruta, cache=False
            )  # sin copia en ~/.cache
        except Exception:
            raise AgenteError("No se pudo leer el archivo.") from None
    texto = informe["texto"].strip()
    if not texto:
        raise AgenteError("No se encontró texto legible en el archivo.")
    paginas = len(informe["calidad"]["paginas"]) or 1
    aviso = ""
    if paginas >= 2 and len(texto) / paginas < MIN_CARACTERES_PAGINA:
        aviso = (
            f"Se leyeron solo {len(texto):,} caracteres en {paginas} páginas: "
            "probablemente es un escaneo sin texto legible. Pida el original o una copia en Word."
        )
    return {"texto": texto, "aviso": aviso}


def checklist_acto(texto):
    """Checklist del acto (actos/<acto>.md) si el texto lo nombra; si no, vacío."""
    for f in sorted(ACTOS.glob("*.md")):
        if f.stem in texto.lower():
            return f.read_text(encoding="utf-8")
    return ""


def contexto_documentos(documentos):
    """Une los documentos hasta AGENTE_MAX_CONTEXTO caracteres. Devuelve el texto, los
    nombres recortados u omitidos y los de lectura deficiente: ninguno es silencioso."""
    partes, total, recortados, deficientes = [], 0, [], []
    for d in documentos:
        resto = max(0, settings.AGENTE_MAX_CONTEXTO - total)
        if len(d["texto"]) > resto:
            recortados.append(d["nombre"])
        texto = d["texto"][:resto]
        total += len(texto)
        marca = ""
        if d.get("aviso"):
            deficientes.append(d["nombre"])
            marca = f"[LECTURA DEFICIENTE: {d['aviso']}]\n"
        partes.append(f"=== {d['nombre']} ===\n{marca}{texto}")
    return "\n\n".join(partes), recortados, deficientes


def _claude(sistema):
    return [
        "claude",
        "-p",
        "--system-prompt",
        sistema,
        "--tools",
        "WebSearch",
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        "WebSearch",
        "--disable-slash-commands",
        "--strict-mcp-config",
        "--no-session-persistence",
    ], None


def _codex(sistema):
    salida = Path(tempfile.mkstemp(suffix=".txt")[1])
    # --ignore-user-config: no hereda el modelo, el esfuerzo ni los hooks personales.
    # --search es opción del `codex` principal (0.167+), va antes de `exec`.
    cmd = ["codex", "--search", "exec", "--ignore-user-config", "-s", "read-only"]
    if settings.AGENTE_CODEX_MODELO:
        cmd += ["-m", settings.AGENTE_CODEX_MODELO]
    return [
        *cmd, "-c", "model_reasoning_effort=low", "--ephemeral",
        "--skip-git-repo-check", "-o", str(salida), "-",
    ], salida  # fmt: skip


def _bedrock(sistema):
    # La entrada (con los documentos) va en un archivo 0600 que se borra, nunca en argv.
    entrada = Path(tempfile.mkstemp(suffix=".json")[1])
    return [
        "aws", "bedrock-runtime", "converse", "--model-id", settings.AGENTE_BEDROCK_MODELO,
        "--cli-input-json", f"file://{entrada}", "--output", "json",
    ], entrada  # fmt: skip


# Lista de permitidos, no de bloqueo: ninguna clave del ERP llega al agente.
ENTORNO_PERMITIDO = (
    "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT",
    "USERPROFILE", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "APPDATA", "LOCALAPPDATA", "PATHEXT", "COMSPEC",
    # Bedrock: región y modelo; las credenciales las da el rol de la instancia (o AWS_PROFILE en local).
    "CLAUDE_CODE_USE_BEDROCK", "AWS_REGION", "AWS_DEFAULT_REGION", "AWS_PROFILE", "ANTHROPIC_MODEL",
    "ANTHROPIC_SMALL_FAST_MODEL", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
)  # fmt: skip
PROVEEDORES = {"claude": _claude, "bedrock": _bedrock}
# codex no puede quitarse el shell: con `-s read-only` aún lee el disco. Solo con
# opt-in explícito y en un usuario del sistema sin acceso al ERP ni a sus claves.
if settings.AGENTE_CODEX_PERMITIDO:
    PROVEEDORES["codex"] = _codex


def _texto_converse(crudo):
    """Une los bloques de texto; descarta el razonamiento interno del modelo."""
    try:
        bloques = json.loads(crudo)["output"]["message"]["content"]
    except (ValueError, KeyError, TypeError):
        return ""
    return "\n".join(b["text"] for b in bloques if "text" in b)


def consultar(pregunta, documentos=(), historial=()):
    """Devuelve (respuesta, documentos_recortados). La pregunta y los documentos van por
    stdin (no por argumentos, que `ps` deja ver). Corre en un directorio vacío
    y sin las claves del ERP en el entorno."""
    proveedor = settings.AGENTE_PROVEEDOR
    if proveedor not in PROVEEDORES or (
        proveedor == "bedrock" and not settings.AGENTE_BEDROCK_MODELO
    ):
        raise AgenteError("Proveedor del agente no configurado.")
    prompt = ""
    if historial:
        prompt += "Conversación previa (de más antigua a más reciente):\n"
        prompt += "\n".join(f"{rol.upper()}: {texto}" for rol, texto in historial)
        prompt += "\n\n"
    prompt += f"Pregunta del abogado:\n{pregunta}"
    recortados = deficientes = []
    if documentos:
        contexto, recortados, deficientes = contexto_documentos(documentos)
        prompt += f"\n\nDocumentos del cliente:\n{contexto}"
        prompt += f"\n\nCOTEJO DEL SISTEMA (calculado por código):\n{cotejo.cotejar(documentos)}"
    # El acto lo dice el abogado, no un asiento histórico dentro de un documento.
    acto = checklist_acto(pregunta + " " + " ".join(t for _, t in historial))
    if acto:
        prompt += f"\n\nCHECKLIST DEL ACTO:\n{acto}"
    if deficientes:
        prompt += (
            "\n\nAVISO DEL SISTEMA: se leyeron casi vacíos (probables escaneos): "
            + ", ".join(deficientes)
            + ". No concluyas que falta lo que pudo estar en ellos: ponlos en «Falta» "
            "como «lectura ilegible, pedir mejor copia»."
        )
    if recortados:
        prompt += (
            "\n\nAVISO DEL SISTEMA: por tamaño se recortó o se omitió el final de: "
            + ", ".join(recortados)
            + ". El estudio es PARCIAL: dilo en la Conclusión y no afirmes «No consta» "
            "sobre lo que pudo estar en la parte cortada."
        )
    sistema = prompt_sistema()
    cmd, salida = PROVEEDORES[proveedor](sistema)
    if proveedor == "codex":  # codex no tiene opción de system prompt
        prompt = f"{sistema}\n\n---\n\n{prompt}"
    if proveedor == "bedrock":
        salida.write_text(
            json.dumps(
                {
                    "system": [{"text": sistema}],
                    "messages": [{"role": "user", "content": [{"text": prompt}]}],
                    "inferenceConfig": {"maxTokens": 4000},
                }
            ),
            encoding="utf-8",
        )
        prompt = ""
    env = {k: os.environ[k] for k in ENTORNO_PERMITIDO if k in os.environ}
    if not _cupo.acquire(blocking=False):
        raise AgenteError("El agente está atendiendo otras consultas. Reintente.")
    try:
        with tempfile.TemporaryDirectory() as vacio:
            r = subprocess.run(  # noqa: S603 - argv fijo; la entrada va por stdin
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=settings.AGENTE_TIMEOUT,
                cwd=vacio,
                env=env,
            )
        if proveedor == "bedrock":
            texto = _texto_converse(r.stdout) if r.returncode == 0 else ""
        else:
            texto = salida.read_text(encoding="utf-8") if salida else r.stdout
    except subprocess.TimeoutExpired:
        raise AgenteError("El agente tardó demasiado. Reformule o reintente.") from None
    except FileNotFoundError:
        raise AgenteError(f"No se encontró «{cmd[0]}» en el servidor.") from None
    finally:
        _cupo.release()
        if salida:
            salida.unlink(missing_ok=True)
    if r.returncode or not texto.strip():
        if "authenticate" in (r.stderr + r.stdout).lower():
            raise AgenteError(
                "La sesión de Claude del servidor venció. Ejecute «claude auth login» en el servidor."
            )
        raise AgenteError(
            "El agente no pudo responder. Revise su sesión en el servidor."
        )
    return texto.strip(), recortados
