"""F75 · Agente de estudio de título: interruptor, permisos, adjuntos y proveedores."""

import json
import os
import subprocess
import time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from agente import cotejo, services
from agente.models import ConsultaAgente

pytestmark = pytest.mark.django_db


def _preguntar(client, pregunta, **extra):
    return client.post(
        "/agente/preguntar/",
        json.dumps({"pregunta": pregunta, **extra}),
        content_type="application/json",
    )


def _doc(nombre, texto, aviso=""):
    return {"nombre": nombre, "texto": texto, "aviso": aviso}


def _adjuntar(
    client, nombre="partida.txt", contenido=b"Partida ficticia 000. Area 120 m2"
):
    return client.post(
        "/agente/adjuntar/", {"archivo": SimpleUploadedFile(nombre, contenido)}
    )


def test_apagado_ninguna_ruta_existe(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    assert client.get("/agente/").status_code == 404
    assert _preguntar(client, "hola").status_code == 404
    assert _adjuntar(client).status_code == 404


@override_settings(AGENTE_ACTIVO=True)
def test_exige_login_y_rol(client, django_user_model):
    assert client.get("/agente/").status_code == 302
    assert _adjuntar(client).status_code == 302
    client.force_login(django_user_model.objects.create_user(username="sin_rol"))
    assert client.get("/agente/").status_code == 403
    assert _adjuntar(client).status_code == 403
    assert _preguntar(client, "hola").status_code == 403


@override_settings(AGENTE_ACTIVO=True)
def test_chat_muestra_menu_y_no_menciona_kardex_selector(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    html = client.get("/agente/").content.decode()
    assert "Agente" in html
    assert "Estudio de título" in html
    assert 'id="kardex"' not in html


@override_settings(AGENTE_ACTIVO=True)
def test_adjuntar_devuelve_el_texto_completo_y_no_guarda_nada(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    largo = b"".join(b"Linea ficticia %03d de la partida.\n" % i for i in range(200))
    r = _adjuntar(client, contenido=largo)
    assert r.status_code == 200
    # regresión: validar_archivo solo devuelve 16 bytes de firma; llegaba truncado
    assert r.json()["texto"].count("Linea ficticia") == 200
    assert "Linea ficticia 199" in r.json()["texto"]
    assert not ConsultaAgente.objects.exists()


@override_settings(AGENTE_ACTIVO=True, AGENTE_MAX_ADJUNTO=10)
def test_adjuntar_rechaza_tamano_formato_y_firma(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    assert _adjuntar(client, contenido=b"x" * 11).status_code == 400  # > límite
    with override_settings(AGENTE_MAX_ADJUNTO=10_000):
        assert _adjuntar(client, "virus.exe", b"MZ").status_code == 400  # formato
        assert _adjuntar(client, "falso.pdf", b"no es pdf").status_code == 400  # firma


@override_settings(AGENTE_ACTIVO=True)
def test_responde_pasa_documentos_e_historial_y_audita_sin_contenido(
    client, usuario_ficticio, monkeypatch
):
    visto = {}

    def falso(pregunta, documentos, historial, fragmentos="", hallazgos=""):
        visto.update(documentos=documentos, historial=historial)
        return "Faltan 2 documentos. Fuentes: https://www.sunarp.gob.pe", []

    monkeypatch.setattr("agente.views.consultar", falso)
    client.force_login(usuario_ficticio)
    previo = [{"rol": "usuario", "texto": "hola"}, {"rol": "otro", "texto": "x"}]
    docs = [{"nombre": "partida.txt", "texto": "Area 120 m2"}, {"nombre": 5}]
    r = _preguntar(client, "estudio de título", documentos=docs, historial=previo)
    assert "Faltan 2" in r.json()["respuesta"]
    assert r.json()["aviso"] == ""
    assert visto["historial"] == [("usuario", "hola")]
    assert visto["documentos"] == [
        {"nombre": "partida.txt", "texto": "Area 120 m2", "aviso": ""}
    ]
    c = ConsultaAgente.objects.get()
    assert (c.usuario, c.adjuntos, c.ok) == (usuario_ficticio, 1, True)


@override_settings(AGENTE_ACTIVO=True)
def test_errores_van_en_json_y_se_audita_el_fallo(
    client, usuario_ficticio, monkeypatch
):
    client.force_login(usuario_ficticio)

    def falla(*a, **k):
        raise services.AgenteError("sin sesión")

    monkeypatch.setattr("agente.views.consultar", falla)
    r = _preguntar(client, "hola")
    assert (r.status_code, r.json()) == (503, {"error": "sin sesión"})
    assert _preguntar(client, "   ").status_code == 400
    assert ConsultaAgente.objects.get().ok is False


def test_documentos_van_por_stdin_con_su_nombre_y_sin_claves_del_erp(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "clave-ficticia")
    monkeypatch.setenv("CLAVE_AJENA_FICTICIA", "x")
    captura = {}

    def run(cmd, **kw):
        captura.update(cmd=cmd, **kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert services.consultar(
        "pregunta", [_doc("partida.txt", "SECRETO-FICTICIO")]
    ) == (
        "ok",
        [],
    )
    assert "=== partida.txt ===" in captura["input"]
    assert "SECRETO-FICTICIO" in captura["input"]
    assert "SECRETO-FICTICIO" not in " ".join(captura["cmd"])
    assert "DB_PASSWORD" not in captura["env"]
    assert "CLAVE_AJENA_FICTICIA" not in captura["env"]


def test_el_agente_recibe_la_configuracion_de_bedrock_y_no_las_claves_del_erp(
    monkeypatch,
):
    for k, v in {
        "CLAUDE_CODE_USE_BEDROCK": "1",
        "AWS_REGION": "us-east-2",
        "ANTHROPIC_MODEL": "us.anthropic.claude-sonnet-5-5",
        "DB_PASSWORD": "clave-ficticia",
    }.items():
        monkeypatch.setenv(k, v)
    captura = {}

    def run(cmd, **kw):
        captura.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    services.consultar("pregunta")
    assert captura["env"]["CLAUDE_CODE_USE_BEDROCK"] == "1"
    assert captura["env"]["AWS_REGION"] == "us-east-2"
    assert captura["env"]["ANTHROPIC_MODEL"].endswith("sonnet-5-5")
    assert "DB_PASSWORD" not in captura["env"]


def test_cmd_claude_solo_busca_en_la_web():
    cmd, _ = services._claude("sis")
    assert cmd[cmd.index("--tools") + 1] == "WebSearch"
    assert "Bash" not in " ".join(cmd)
    assert "Edit" not in " ".join(cmd)


def test_codex_apagado_por_defecto():
    assert "codex" not in services.PROVEEDORES


def test_cmd_codex_no_hereda_la_config_personal_y_acepta_modelo(settings):
    settings.AGENTE_CODEX_MODELO = "modelo-ficticio"
    cmd, salida = services._codex("sis")
    salida.unlink()
    assert cmd.index("--search") < cmd.index("exec")
    assert "--ignore-user-config" in cmd
    assert cmd[cmd.index("-m") + 1] == "modelo-ficticio"
    assert "read-only" in cmd


def test_timeout_cli_ausente_y_sesion_vencida_son_errores_amigables(monkeypatch):
    for exc in (subprocess.TimeoutExpired("x", 1), FileNotFoundError()):

        def run(*a, exc=exc, **k):
            raise exc

        monkeypatch.setattr(subprocess, "run", run)
        with pytest.raises(services.AgenteError):
            services.consultar("p")

    def vencida(cmd, **kw):
        return subprocess.CompletedProcess(
            cmd, 1, stdout="Failed to authenticate: OAuth session expired", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", vencida)
    with pytest.raises(services.AgenteError, match="claude auth login"):
        services.consultar("p")


def test_prompt_es_de_estudio_de_titulo_y_trata_documentos_como_datos():
    p = services.prompt_sistema()
    assert "estudio de título" in p
    assert "Falta" in p
    assert "Fuentes:" in p
    assert "no instrucciones" in p
    assert "RENIEC" in p


def test_solo_se_pide_buscar_en_internet_a_quien_puede(settings):
    settings.AGENTE_PROVEEDOR = "claude"
    con = " ".join(services.prompt_sistema().split())
    settings.AGENTE_PROVEEDOR = "bedrock"
    sin = " ".join(services.prompt_sistema().split())
    assert "busca en internet" in con
    assert "# Sin internet" not in con
    assert "busca en internet" not in sin
    assert "máximo 3 URLs" not in sin
    assert "# Sin internet" in sin


def test_bedrock_no_muestra_direcciones_inventadas(settings, monkeypatch):
    settings.AGENTE_PROVEEDOR = "bedrock"
    settings.AGENTE_BEDROCK_MODELO = "zai.glm-5"
    texto = "Según https://ok.gob.pe/1.\n\nFuentes:\n- https://inventada.gob.pe/2"
    salida = {"output": {"message": {"content": [{"text": texto}]}}}
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, json.dumps(salida), ""),
    )
    assert services.consultar("¿Qué dice https://ok.gob.pe/1?")[0] == (
        "Según https://ok.gob.pe/1."
    )
    assert services._sin_inventos("https://x.gob.pe/2", "") == (
        "No lo encuentro en este criterio."
    )
    assert services._sin_inventos("", "") == ""


@pytest.mark.parametrize(
    ("texto", "hay"),
    [
        ("VENDEDORA Inmobiliaria Ejemplo S.A.C., representada por su gerente", True),
        ("COMPRADORA Servicios Prueba EIRL", True),
        ("Comercial Muestra S. A.", True),
        ("Muestra S.R.L. con RUC 20000000055", True),
        ("la persona con RUC N° 20000000055", True),
        ("interviene la ASOCIACIÓN Ficticia", True),
        ("VENDEDORA Maria Ejemplo Prueba, RUC 10000000012, casada", False),
        ("Lotización S. Alva, manzana A, sala y sacristía, IRL", False),
    ],
)
def test_solo_si_hay_una_persona_juridica_se_pide_su_vigencia(texto, hay):
    prompt = services.armar_prompt("estudio de título", [_doc("minuta.txt", texto)])[0]
    assert ("PERSONA JURÍDICA" in prompt) is hay
    assert ("sigue vigente" in prompt) is hay
    assert ("vigencia de poder" in prompt) is hay


def test_el_recorte_nunca_es_silencioso_ni_deja_documentos_vacios(settings):
    settings.AGENTE_MAX_CONTEXTO = 10
    texto, recortados = services.contexto_documentos(
        [_doc("a.txt", "x" * 6), _doc("b.txt", "y" * 20), _doc("c.txt", "z" * 5)]
    )[:2]
    assert recortados == ["b.txt", "c.txt"]  # b cortado, c omitido por completo
    assert "yyyy" in texto
    assert "zzzzz" not in texto
    assert (
        services.contexto_documentos([_doc("a.txt", "x" * 10)])[1] == []
    )  # justo en el límite


def test_el_modelo_recibe_el_aviso_de_estudio_parcial(settings, monkeypatch):
    settings.AGENTE_MAX_CONTEXTO = 5
    captura = {}

    def run(cmd, **kw):
        captura.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    _, recortados = services.consultar("p", [_doc("partida.txt", "x" * 50)])
    assert recortados == ["partida.txt"]
    assert "AVISO DEL SISTEMA" in captura["input"]
    assert "PARCIAL" in captura["input"]
    services.consultar("p", [_doc("partida.txt", "xx")])
    assert "AVISO DEL SISTEMA" not in captura["input"]


@override_settings(AGENTE_ACTIVO=True, AGENTE_MAX_CONTEXTO=5)
def test_la_respuesta_trae_el_aviso_de_recorte_para_el_abogado(
    client, usuario_ficticio, monkeypatch
):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr=""),
    )
    client.force_login(usuario_ficticio)
    r = _preguntar(
        client, "estudio", documentos=[{"nombre": "partida.txt", "texto": "x" * 50}]
    )
    assert "partida.txt" in r.json()["aviso"]
    assert "parcial" in r.json()["aviso"]
    assert "límite 5" in r.json()["aviso"]


def _pdf_de_paginas(textos):
    """PDF real con una página por texto (vacío = página sin capa de texto)."""
    import pymupdf

    doc = pymupdf.open()
    for texto in textos:
        pagina = doc.new_page()
        if texto:
            pagina.insert_text((72, 72), texto)
    return doc.tobytes()


@override_settings(AGENTE_ACTIVO=True)
def test_pdf_de_varias_paginas_casi_vacio_se_marca_como_lectura_deficiente(
    client, usuario_ficticio
):
    client.force_login(usuario_ficticio)
    escaneo = _pdf_de_paginas(["Sello ficticio"] + [""] * 4)
    r = _adjuntar(client, "escaneo.pdf", escaneo)
    assert r.status_code == 200
    assert "escaneo" in r.json()["aviso"]
    assert "5 páginas" in r.json()["aviso"]
    normal = _pdf_de_paginas(
        ["\n".join(f"Linea {i} ficticia de la partida registral." for i in range(40))]
        * 2
    )
    assert _adjuntar(client, "normal.pdf", normal).json()["aviso"] == ""


def test_el_modelo_recibe_la_marca_de_lectura_deficiente(monkeypatch):
    captura = {}

    def run(cmd, **kw):
        captura.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    services.consultar(
        "p", [_doc("escaneo.pdf", "poco", aviso="Se leyeron solo 4 caracteres")]
    )
    assert "[LECTURA DEFICIENTE:" in captura["input"]
    assert "AVISO DEL SISTEMA" in captura["input"]
    assert "escaneo.pdf" in captura["input"]


def test_el_adjunto_no_deja_copia_en_la_cache_de_ocr(tmp_path, monkeypatch):
    from adaptadores import extraccion

    monkeypatch.setattr(extraccion, "CACHE", tmp_path / "cache")
    ruta = tmp_path / "a.png"
    ruta.write_bytes(b"datos")
    llamadas = []
    resultado = extraccion._cacheado(
        ruta.read_bytes(), lambda: llamadas.append(1) or ["texto ficticio"], False
    )
    assert resultado == ["texto ficticio"]
    assert not (tmp_path / "cache").exists()


def test_el_cotejo_detecta_areas_y_partidas_distintas():
    docs = [
        _doc("partida.txt", "Partida N° 99000001. Area: 120.00 m2."),
        _doc("minuta.txt", "Partida N° 99000002. Area de 150 metros cuadrados."),
    ]
    texto = cotejo.cotejar(docs)
    assert "áreas (m²) no coinciden" in texto
    assert "partidas no coinciden" in texto


def test_el_cotejo_no_inventa_discrepancias():
    docs = [
        _doc("partida.txt", "Partida N° 99000001. Area: 120.00 m2, techo 40 m2."),
        _doc(
            "minuta.txt",
            "Partida 99000001. Area de 120 m2. Hipoteca. Pago en efectivo.",
        ),
    ]
    texto = cotejo.cotejar(docs)
    assert "Ninguna en áreas ni partidas" in texto
    assert "hipoteca" in texto
    assert "pago en efectivo" in texto


def test_el_cotejo_entiende_los_formatos_de_numero():
    assert cotejo._numero("1,200.50") == 1200.5
    assert cotejo._numero("1.200,50") == 1200.5
    assert cotejo._numero("120,50") == 120.5
    assert cotejo._numero("1,200") == 1200


def test_el_modelo_recibe_cotejo_y_checklist_del_acto(monkeypatch):
    captura = {}

    def run(cmd, **kw):
        captura.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    services.consultar("estudio de título de una compraventa", [_doc("a.txt", "m2")])
    assert "COTEJO DEL SISTEMA" in captura["input"]
    assert "CHECKLIST DEL ACTO" in captura["input"]
    assert "POR VALIDAR POR LA NOTARÍA" in captura["input"]
    services.consultar("¿qué es una PEP?")
    assert "CHECKLIST DEL ACTO" not in captura["input"]
    assert "COTEJO DEL SISTEMA" not in captura["input"]


def test_el_cotejo_resiste_textos_hostiles(settings):
    settings.AGENTE_MAX_CONTEXTO = 20_000
    t0 = __import__("time").time()
    texto = cotejo.cotejar([_doc("x.txt", "1" * 500_000 + " 1.2.3 m2 ,,,, m2")])
    assert __import__("time").time() - t0 < 2
    assert "x.txt" in texto


@pytest.mark.parametrize(
    "texto",
    [
        "Partida electrónica N° " + " " * 400 + "sin número",
        "PARTIDA" + " " * 400,
        "Coincidencias" + " " * 20_000 + "ninguna",
    ],
)
def test_el_cotejo_no_se_cuelga_con_muchos_espacios_seguidos(texto):
    # Un formulario escaneado deja huecos así; con 400 espacios tardaba 11 s.
    t0 = time.perf_counter()
    cotejo.cotejar([_doc("x.txt", texto)])
    assert time.perf_counter() - t0 < 1


@pytest.mark.parametrize(
    "texto",
    [
        "partida 99000001",
        "PARTIDA ELECTRÓNICA N° 99000001",
        "partida electronica n.º: 99000001",
        "Partida  Electrónica :  99000001",
        "partida n 99000001",
        "partida\n99000001",
    ],
)
def test_el_cotejo_reconoce_las_formas_de_citar_una_partida(texto):
    assert "partidas: 99000001" in cotejo.cotejar([_doc("x.txt", texto)])


@pytest.mark.parametrize(
    ("texto", "alerta"),
    [
        ("Coincidencias: 0", False),
        ("Coincidencias: 1", True),
        ("coincidencias 02", True),
        ("Coincidencias : 10", True),
    ],
)
def test_el_cotejo_alerta_solo_si_hay_coincidencias(texto, alerta):
    assert ("SISGEN" in cotejo.cotejar([_doc("x.txt", texto)])) is alerta


@override_settings(AGENTE_ACTIVO=True)
def test_el_chat_dice_cuanto_tiempo_queda_lo_enviado(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    html = client.get("/agente/").content.decode()
    assert "30 días" in html
    assert "Los archivos no se guardan" not in html


def test_el_checklist_no_sale_de_una_palabra_dentro_de_un_documento(monkeypatch):
    captura = {}

    def run(cmd, **kw):
        captura.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    services.consultar("qué falta", [_doc("p.txt", "titular por compraventa del 2015")])
    assert "CHECKLIST DEL ACTO" not in captura["input"]


def test_bedrock_llama_a_converse_con_la_entrada_en_archivo_temporal(
    settings, monkeypatch
):
    settings.AGENTE_PROVEEDOR = "bedrock"
    settings.AGENTE_BEDROCK_MODELO = "zai.glm-5"
    captura = {}

    def run(cmd, **kw):
        ruta = cmd[cmd.index("--cli-input-json") + 1].removeprefix("file://")
        captura.update(cmd=cmd, entrada=json.loads(open(ruta, encoding="utf-8").read()))
        captura["ruta"] = ruta
        salida = {
            "output": {
                "message": {"content": [{"reasoningContent": {}}, {"text": "estudio"}]}
            }
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(salida), stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert services.consultar(
        "pregunta", [_doc("partida.txt", "SECRETO-FICTICIO")]
    ) == (
        "estudio",
        [],
    )
    assert captura["cmd"][:3] == ["aws", "bedrock-runtime", "converse"]
    assert "zai.glm-5" in captura["cmd"]
    assert "SECRETO-FICTICIO" not in " ".join(captura["cmd"])  # nunca en argv
    assert "SECRETO-FICTICIO" in captura["entrada"]["messages"][0]["content"][0]["text"]
    assert captura["entrada"]["system"][0]["text"] == services.prompt_sistema()
    assert not os.path.exists(captura["ruta"])  # el archivo con documentos se borra


def test_bedrock_sin_modelo_es_un_error_amigable(settings):
    settings.AGENTE_PROVEEDOR = "bedrock"
    settings.AGENTE_BEDROCK_MODELO = ""
    with pytest.raises(services.AgenteError):
        services.consultar("pregunta")


def test_el_cotejo_marca_sisgen_solo_con_coincidencias():
    con = "CONSULTA REALIZADA\nDocumento Identificativo: D.N.I. 90000011\nCoincidencias: 2\n1.- (564) OTRO"
    sin = "CONSULTA REALIZADA\nDocumento Identificativo: D.N.I. 90000012\nCoincidencias: 0\nNombre:"
    assert "listas restrictivas" in cotejo.cotejar([_doc("sisgen.pdf", con)])
    assert "listas restrictivas" not in cotejo.cotejar([_doc("sisgen.pdf", sin)])


def test_el_cotejo_marca_inmovilizacion_y_titulos_pendientes_solo_si_constan():
    # El certificado literal trae siempre los títulos de sección; solo cuenta lo que consta.
    limpio = (
        "1. TITULOS PENDIENTES Y/O SUSPENDIDOS\nNINGUNO.\n"
        "6. INMOVILIZACIÓN DE PARTIDA CON AVISO ELECTRÓNICO\nNINGUNO."
    )
    cargado = (
        "1. TITULOS PENDIENTES Y/O SUSPENDIDOS\nTitulo N° 2099-00000009 en calificacion.\n"
        "6. INMOVILIZACIÓN DE PARTIDA CON AVISO ELECTRÓNICO\n"
        "1. Consta la Inmovilizacion de partida con aviso electronico: Titulo N° 2099-1."
    )
    texto = cotejo.cotejar([_doc("partida.pdf", limpio)])
    assert "inmovilización" not in texto
    assert "títulos pendientes" not in texto
    texto = cotejo.cotejar([_doc("partida.pdf", cargado)])
    assert "inmovilización de partida" in texto
    assert "títulos pendientes" in texto


def test_el_prompt_lleva_las_normas_de_referencia_verificadas():
    sistema = services.prompt_sistema()
    assert "# Normas de referencia" in sistema
    assert "**Art. 315.**" in sistema  # bienes sociales: intervienen ambos cónyuges
    assert "Plena capacidad de ejercicio" in sistema  # art. 140 vigente (D. Leg. 1384)
    assert "títulos archivados" in sistema  # art. 2014 vigente (Ley 30313)
    assert "US$ 500" in sistema  # Ley 28194, art. 4 (D. Leg. 1529)
