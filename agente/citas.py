"""FR-012/FR-013: el modelo cita con [F#]; el código conserva solo los marcadores de
fragmentos que de verdad se enviaron. No depende de que el modelo obedezca."""

import json
import re

_MARCA = re.compile(r"\[F(\d+)\]")


def validar(texto, fragmentos):
    """Devuelve (texto sin marcas inventadas ni repetidas, citas usadas, sin_respaldo)."""
    usados = set()

    def revisar(m):
        n = int(m.group(1))
        if not 1 <= n <= len(fragmentos):
            return " "  # no "": uniría lo que separaba (`https:[F99]//…`)
        usados.add(n)
        return m.group(0)

    limpio = _MARCA.sub(revisar, texto)
    limpio = re.sub(r"(\[F\d+\])(?:\s*\1)+", r"\1", limpio)  # [F1][F1] → [F1]
    # El espacio que dejó una marca borrada, solo si el signo cierra: `https ://…` no se une.
    limpio = re.sub(r"(?<![ \t])[ \t]++([.,;:])(?=[\s)]|$)", r"\1", limpio)
    citas = [{"n": n, **fragmentos[n - 1]} for n in sorted(usados)]
    return limpio, citas, bool(fragmentos) and not citas


# Con protocolo, con www o un dominio .pe con ruta. Llega hasta donde llega la pantalla
# (`aHtml` en agente.js): si fuera más corto, se escaparía lo que ella vuelve enlace.
_ENLACE = re.compile(
    r"(?:https?://|\bwww\.|(?<![\w@./-])(?:[\w-]++\.)++pe/)[^\s)]*",
    re.I,
)
_TITULO_FUENTES = re.compile(r"\W*fuentes\b", re.I)
_LETRA = re.compile(r"[^\W\d_]")
# Python toma algunos como espacio y el navegador no: cada uno vería otra dirección.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _direccion(url):
    return re.sub(r"^https?://", "", url.casefold()).rstrip(".,;:?!/*\"'»”]")


def quitar_enlaces(texto, recibido):
    """FR-042: el modelo sin internet no visitó nada, así que solo valen las
    direcciones que venían en lo que recibió. No depende de que obedezca."""
    recibidas = {_direccion(u) for u in _ENLACE.findall(recibido)}

    def inventada(url):
        return _direccion(url) not in recibidas

    def revisar(m):
        return "" if inventada(m.group(0)) else m.group(0)

    lineas, en_fuentes = [], False
    for linea in _CONTROL.sub(" ", texto).split("\n"):
        en_fuentes = en_fuentes or bool(_TITULO_FUENTES.match(linea))
        limpia = _ENLACE.sub(revisar, linea)
        if limpia != linea:
            if not _LETRA.search(limpia) or (en_fuentes and not _MARCA.search(limpia)):
                continue  # era solo la dirección, o una fuente que no visitó
            limpia = re.sub(r"\[([^\[\]]*)\]\(\)", r"\1", limpia)  # [texto]() → texto
            limpia = limpia.replace(" ()", "").replace("()", "").rstrip()
            if any(map(inventada, _ENLACE.findall(limpia))):
                continue  # al borrar un trozo se armó otra
        lineas.append(limpia)
    limpio = "\n".join(lineas).rstrip()
    resto, _, ultima = limpio.rstrip(" *#:\t\n").rpartition("\n")
    # Si quedó el título sin ninguna fuente, también sobra.
    return resto.rstrip() if _TITULO_FUENTES.fullmatch(ultima) else limpio


def _plano(texto):
    return re.sub(r"\s+", "", texto).casefold()


def _numeros(sustento, total):
    vistos = set()
    for s in sustento if isinstance(sustento, list) else []:
        m = re.fullmatch(r"\[?F?(\d+)\]?", str(s).strip())
        if m and 1 <= int(m.group(1)) <= total:
            vistos.add(int(m.group(1)))
    return sorted(vistos)


def validar_hallazgos(crudo, documento, reglas_ids, total_fragmentos):
    """FR-031: conserva solo los hallazgos de reglas enviadas cuya cita está literal en
    el documento (sin contar espacios ni mayúsculas); el sustento, solo de [F#] enviados."""
    # Se lee entera: buscar un arreglo dentro tomaría el `sustento` de un hallazgo suelto.
    crudo = (
        crudo.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    )
    try:
        datos = json.loads(crudo)
    except ValueError:
        datos = None
    if not isinstance(datos, list) or not all(
        isinstance(h, dict) and {"regla", "cita"} <= h.keys() for h in datos
    ):  # nunca como «sin hallazgos»: nadie lo revisó
        raise ValueError("El modelo no devolvió una lista de hallazgos.")
    doc = _plano(documento)
    validos = []
    for h in datos:
        cita = h.get("cita")
        if h.get("regla") not in reglas_ids or not isinstance(cita, str):
            continue
        if not cita.strip() or _plano(cita) not in doc:
            continue
        validos.append(
            {
                "regla": h["regla"],
                "cita": cita.strip(),
                "explicacion": str(h.get("explicacion", ""))[:2000],
                "sustento": _numeros(h.get("sustento"), total_fragmentos),
            }
        )
    return validos
