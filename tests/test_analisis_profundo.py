"""US8: análisis profundo en segundo plano. El modelo es un doble; nada sale a la red."""

import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import IntegrityError, transaction

from agente import services
from agente.models import (
    Analisis,
    Area,
    ConsultaAgente,
    Conversacion,
    Fuente,
    Membresia,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]


@pytest.fixture(autouse=True)
def _activo(settings, tmp_path):
    settings.AGENTE_ACTIVO = True
    settings.AGENTE_TEMP_DIR = tmp_path
    settings.AGENTE_PROVEEDOR = "bedrock"
    settings.AGENTE_BEDROCK_MODELO = "zai.rapido-ficticio"
    settings.AGENTE_BEDROCK_MODELO_PROFUNDO = "zai.profundo-ficticio"


@pytest.fixture
def modelo_doble(monkeypatch):
    """Sustituye la llamada al modelo; `respuestas` admite textos o excepciones."""
    respuestas, vistos = ["Borrador ficticio.", "Respuesta final ficticia."], []

    def llamar(sistema, prompt, profundo=False):
        vistos.append({"sistema": sistema, "prompt": prompt, "profundo": profundo})
        r = respuestas[len(vistos) - 1]
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(services, "llamar", llamar)
    llamar.respuestas, llamar.vistos = respuestas, vistos
    return llamar


def _pedir(client, **datos):
    cuerpo = {"pregunta": "Estudio ficticio", "profundo": True, **datos}
    return client.post(
        "/agente/preguntar/", json.dumps(cuerpo), content_type="application/json"
    )


def _temporales(tmp_path):
    return list((tmp_path / "analisis").glob("*"))


DOCUMENTOS = [{"nombre": "minuta.txt", "texto": "CONTENIDO-FICTICIO de la minuta"}]


def test_el_analisis_espera_en_la_cola_sin_guardar_nada_en_la_base(
    client, usuario_ficticio, modelo_doble, tmp_path
):
    client.force_login(usuario_ficticio)
    r = _pedir(client, documentos=DOCUMENTOS)
    assert r.status_code == 202
    a = Analisis.objects.get(pk=r.json()["analisis"])
    assert (a.usuario, a.estado, a.paso) == (usuario_ficticio, Analisis.PENDIENTE, 0)
    assert not modelo_doble.vistos  # la petición web no espera al modelo
    assert not Conversacion.objects.exists()
    (temporal,) = _temporales(tmp_path)
    assert "CONTENIDO-FICTICIO" in temporal.read_text(encoding="utf-8")
    assert os.name == "nt" or temporal.stat().st_mode & 0o077 == 0
    d = client.get(f"/agente/analisis/{a.pk}/").json()
    assert (d["estado"], d["paso"]) == ("pendiente", 0)


def test_estudia_revisa_el_borrador_y_guarda_solo_la_respuesta_final(
    client, usuario_ficticio, modelo_doble, tmp_path
):
    fuente = Fuente.objects.create(titulo="Norma F", sha256="n", estado=Fuente.LISTA)
    services.guardar_fragmentos(fuente, [("Art. 1", "estudio ficticio", True, "")])
    modelo_doble.respuestas[1] = "Final con respaldo [F1] y uno inventado [F9]."
    client.force_login(usuario_ficticio)
    pk = _pedir(client, documentos=DOCUMENTOS).json()["analisis"]
    call_command("procesar_fuentes")

    primera, segunda = modelo_doble.vistos
    assert primera["profundo"] is True
    assert segunda["profundo"] is True
    assert "Borrador ficticio." not in primera["prompt"]
    assert "Borrador ficticio." in segunda["prompt"]
    for vista in (primera, segunda):  # la revisión vuelve a ver los documentos
        assert "CONTENIDO-FICTICIO" in vista["prompt"]
        assert "análisis profundo" in vista["sistema"]

    d = client.get(f"/agente/analisis/{pk}/").json()
    conversacion = Conversacion.objects.get()
    assert (d["estado"], d["conversacion"]) == ("lista", conversacion.id)
    assert "[F1]" in d["respuesta"]
    assert "[F9]" not in d["respuesta"]  # FR-012: el servidor quita la cita inventada
    assert [c["n"] for c in d["citas"]] == [1]
    assert [m.rol for m in conversacion.mensajes.all()] == ["usuario", "agente"]
    assert not conversacion.mensajes.filter(texto__contains="Borrador").exists()
    assert _temporales(tmp_path) == []

    c = ConsultaAgente.objects.get()
    assert (c.ok, c.profundo, c.modelo, c.adjuntos) == (
        True,
        True,
        "zai.profundo-ficticio",
        1,
    )


def test_continua_la_conversacion_con_su_criterio_y_su_historial(
    client, usuario_ficticio, modelo_doble
):
    client.force_login(usuario_ficticio)
    c = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Previa", dueno=usuario_ficticio
    )
    c.mensajes.create(rol="usuario", texto="TURNO-PREVIO-FICTICIO")
    _pedir(client, conversacion=c.id, criterio="org")
    call_command("procesar_fuentes")
    assert "TURNO-PREVIO-FICTICIO" in modelo_doble.vistos[0]["prompt"]
    assert Conversacion.objects.get().mensajes.count() == 3


def test_si_falla_la_revision_entrega_el_borrador_con_aviso(
    client, usuario_ficticio, modelo_doble
):
    modelo_doble.respuestas[1] = services.AgenteError("tardó")
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]
    call_command("procesar_fuentes")
    d = client.get(f"/agente/analisis/{pk}/").json()
    assert (d["estado"], d["respuesta"]) == ("lista", "Borrador ficticio.")
    assert "segunda revisión" in d["aviso"]


@pytest.mark.parametrize(
    ("fallo", "mensaje"),
    [
        (services.AgenteError("El agente tardó demasiado."), "tardó demasiado"),
        (RuntimeError("DETALLE-INTERNO"), "No se pudo completar el análisis"),
    ],
)
def test_si_falla_el_estudio_queda_en_error_sin_conversacion_ni_temporal(
    client, usuario_ficticio, modelo_doble, tmp_path, fallo, mensaje
):
    modelo_doble.respuestas[0] = fallo
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]
    call_command("procesar_fuentes")
    d = client.get(f"/agente/analisis/{pk}/").json()
    assert d["estado"] == "error"
    assert mensaje in d["error"]
    assert "DETALLE-INTERNO" not in d["error"]
    assert not Conversacion.objects.exists()
    assert _temporales(tmp_path) == []
    assert ConsultaAgente.objects.get().ok is False
    assert _pedir(client).status_code == 202  # un error no bloquea el siguiente


@pytest.mark.parametrize("falla", ["al guardar la respuesta", "al cerrar"])
def test_si_no_se_puede_guardar_queda_en_error_y_el_worker_sigue(
    client, usuario_ficticio, modelo_doble, monkeypatch, falla
):
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]

    def guardar(*_):
        if falla == "al cerrar":
            return None, "aviso con \0"  # PostgreSQL no lo admite
        raise PermissionDenied("ficticio")

    monkeypatch.setattr(services, "guardar_turno", guardar)
    call_command("procesar_fuentes")
    estado = client.get(f"/agente/analisis/{pk}/").json()
    assert estado["estado"] == "error"
    assert "No se pudo completar" in estado["error"]
    assert not Conversacion.objects.exists()


def test_los_caracteres_que_la_base_no_admite_se_quitan_al_recibirlos(
    client, usuario_ficticio, modelo_doble, settings
):
    settings.AGENTE_MAX_CONTEXTO = 10  # el nombre del adjunto recortado va en el aviso
    client.force_login(usuario_ficticio)
    documentos = [{"nombre": "mi\0nuta\ud800.txt", "texto": "TEXTO\0 FICTICIO " * 9}]
    pk = _pedir(client, pregunta="Estudio\0 ficticio", documentos=documentos).json()[
        "analisis"
    ]
    call_command("procesar_fuentes")
    estado = client.get(f"/agente/analisis/{pk}/").json()
    assert (estado["estado"], estado["titulo"]) == ("lista", "Estudio ficticio")
    assert "minuta.txt" in estado["aviso"]


def test_un_solo_analisis_en_curso_por_usuario(
    client, usuario_ficticio, modelo_doble, tmp_path
):
    client.force_login(usuario_ficticio)
    assert _pedir(client).status_code == 202
    r = _pedir(client)
    assert r.status_code == 409
    assert "en curso" in r.json()["error"]
    assert len(_temporales(tmp_path)) == 1  # el rechazado no deja su temporal
    with pytest.raises(IntegrityError), transaction.atomic():
        Analisis.objects.create(usuario=usuario_ficticio)


def test_cancelar_en_cola_borra_el_temporal_y_no_llama_al_modelo(
    client, usuario_ficticio, modelo_doble, tmp_path
):
    client.force_login(usuario_ficticio)
    pk = _pedir(client, documentos=DOCUMENTOS).json()["analisis"]
    assert client.post(f"/agente/analisis/{pk}/cancelar/").status_code == 204
    assert _temporales(tmp_path) == []
    call_command("procesar_fuentes")
    assert not modelo_doble.vistos
    assert client.get(f"/agente/analisis/{pk}/").json()["estado"] == "cancelado"


@pytest.mark.parametrize("durante", [0, 1])
def test_cancelar_en_marcha_no_guarda_ni_paga_la_segunda_llamada(
    client, usuario_ficticio, monkeypatch, durante
):
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]
    llamadas = []

    def llamar(sistema, prompt, profundo=False):
        if len(llamadas) == durante:
            services.cancelar_analisis(Analisis.objects.get(pk=pk))
        llamadas.append(prompt)
        return "Texto ficticio"

    monkeypatch.setattr(services, "llamar", llamar)
    call_command("procesar_fuentes")
    assert len(llamadas) == durante + 1
    assert Analisis.objects.get(pk=pk).estado == Analisis.CANCELADO
    assert not Conversacion.objects.exists()


def test_borrar_la_conversacion_descarta_su_analisis(
    client, usuario_ficticio, modelo_doble, tmp_path
):
    client.force_login(usuario_ficticio)
    c = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Previa", dueno=usuario_ficticio
    )
    _pedir(client, conversacion=c.id, documentos=DOCUMENTOS)
    client.post(f"/agente/conversaciones/{c.id}/borrar/")
    assert _temporales(tmp_path) == []
    call_command("procesar_fuentes")
    assert not modelo_doble.vistos
    assert not Analisis.objects.exists()


def test_el_analisis_ajeno_no_existe(
    client, usuario_ficticio, administrador_ficticio, modelo_doble
):
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]
    client.force_login(administrador_ficticio)
    assert client.get(f"/agente/analisis/{pk}/").status_code == 404
    assert client.post(f"/agente/analisis/{pk}/cancelar/").status_code == 404
    assert Analisis.objects.get().estado == Analisis.PENDIENTE


def test_no_se_encola_con_un_criterio_ni_una_conversacion_ajenos(
    client, usuario_ficticio, administrador_ficticio, tmp_path
):
    ajena = Area.objects.create(nombre="Ajena F")
    c = Conversacion.objects.create(usuario=administrador_ficticio, titulo="Ajena")
    client.force_login(usuario_ficticio)
    assert _pedir(client, criterio=f"area:{ajena.id}").status_code == 404
    assert _pedir(client, conversacion=c.id).status_code == 404
    assert not Analisis.objects.exists()
    assert _temporales(tmp_path) == []


def test_si_pierde_el_acceso_mientras_espera_no_se_usa_el_criterio(
    client, usuario_ficticio, modelo_doble
):
    legal = Area.objects.create(nombre="Legal F")
    m = Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    client.force_login(usuario_ficticio)
    pk = _pedir(client, criterio=f"area:{legal.id}").json()["analisis"]
    m.delete()
    call_command("procesar_fuentes")
    assert not modelo_doble.vistos
    assert client.get(f"/agente/analisis/{pk}/").json()["estado"] == "error"


def test_si_pierde_el_acceso_durante_el_estudio_no_se_guarda_en_su_conversacion(
    client, usuario_ficticio, monkeypatch
):
    legal = Area.objects.create(nombre="Legal F")
    m = Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    c = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Previa", area=legal
    )
    client.force_login(usuario_ficticio)
    pk = _pedir(client, conversacion=c.pk).json()["analisis"]

    def llamar(*_, **__):
        Membresia.objects.filter(pk=m.pk).delete()
        return "Texto ficticio"

    monkeypatch.setattr(services, "llamar", llamar)
    call_command("procesar_fuentes")
    assert Analisis.objects.get(pk=pk).estado == Analisis.ERROR
    assert not c.mensajes.exists()


def test_un_reinicio_devuelve_el_analisis_a_la_cola(
    client, usuario_ficticio, modelo_doble
):
    client.force_login(usuario_ficticio)
    pk = _pedir(client).json()["analisis"]
    Analisis.objects.filter(pk=pk).update(estado=Analisis.PROCESANDO, paso=2)
    call_command("procesar_fuentes")
    assert client.get(f"/agente/analisis/{pk}/").json()["estado"] == "lista"


@pytest.mark.parametrize("nombre", ["analisis", "modelo"])
def test_la_limpieza_diaria_alcanza_a_los_temporales_de_analisis(tmp_path, nombre):
    carpeta = tmp_path / nombre
    carpeta.mkdir()
    viejo, nuevo = carpeta / "viejo.json", carpeta / "nuevo.json"
    viejo.write_text("{}")
    nuevo.write_text("{}")
    os.utime(viejo, (time.time() - 2 * 86400,) * 2)
    call_command("procesar_fuentes")
    assert not viejo.exists()
    assert nuevo.exists()


def test_la_pagina_ofrece_el_modo_apagado_y_retoma_el_que_esta_en_curso(
    client, usuario_ficticio, modelo_doble
):
    client.force_login(usuario_ficticio)
    html = client.get("/agente/").content.decode()
    assert "Análisis profundo" in html
    assert "analisis: null" in html
    pk = _pedir(client).json()["analisis"]
    assert f"analisis: {pk}" in client.get("/agente/").content.decode()


def test_el_registro_muestra_el_modelo_y_el_modo(client, administrador_ficticio):
    ConsultaAgente.objects.create(
        usuario=administrador_ficticio,
        proveedor="bedrock",
        modelo="zai.profundo-ficticio",
        profundo=True,
        ok=True,
        segundos=90,
    )
    ConsultaAgente.objects.create(  # anterior a FR-041: sin modelo guardado
        usuario=administrador_ficticio, proveedor="bedrock", ok=True, segundos=2
    )
    client.force_login(administrador_ficticio)
    html = client.get("/agente/registro/").content.decode()
    assert "zai.profundo-ficticio" in html
    assert "Análisis profundo" in html
    assert "<td>bedrock</td>" in html


# --- Llamada a Bedrock -------------------------------------------------------------


@pytest.fixture
def converse(monkeypatch):
    """Doble del CLI de AWS: guarda el comando y la entrada, y responde `salida`."""
    captura = {
        "salida": {"output": {"message": {"content": [{"text": "ok ficticio"}]}}}
    }

    def run(cmd, **kw):
        ruta = cmd[cmd.index("--cli-input-json") + 1].removeprefix("file://")
        captura.update(cmd=cmd, timeout=kw["timeout"])
        captura["permisos"] = [
            oct(r.stat().st_mode & 0o777) for r in (Path(ruta).parent, Path(ruta))
        ]
        captura["entrada"] = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps(captura["salida"]), stderr=""
        )

    monkeypatch.setattr(subprocess, "run", run)
    return captura


def test_si_el_agente_esta_ocupado_no_queda_nada_en_el_disco(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(services, "_cupo", threading.BoundedSemaphore(1))
    services._cupo.acquire()
    with pytest.raises(services.AgenteError, match="otras consultas"):
        services.llamar("sistema", "CONTENIDO-FICTICIO")
    assert [r for r in tmp_path.rglob("*") if r.is_file()] == []


def test_la_entrada_del_modelo_vive_en_la_carpeta_que_se_limpia(converse, tmp_path):
    services.llamar("sistema", "CONTENIDO-FICTICIO")
    ruta = Path(_opcion(converse["cmd"], "--cli-input-json").removeprefix("file://"))
    assert ruta.parent == tmp_path / "modelo"
    assert converse["permisos"] == ["0o700", "0o600"]
    assert not ruta.exists()


def _opcion(cmd, nombre):
    return cmd[cmd.index(nombre) + 1]


def test_cada_modo_usa_su_modelo_su_tiempo_y_sus_campos(settings, converse):
    settings.AGENTE_TIMEOUT, settings.AGENTE_TIMEOUT_PROFUNDO = 120, 600
    settings.AGENTE_BEDROCK_EXTRA_PROFUNDO = {"output_config": {"effort": "high"}}

    services.llamar("sis", "pregunta")
    assert _opcion(converse["cmd"], "--model-id") == "zai.rapido-ficticio"
    assert _opcion(converse["cmd"], "--cli-read-timeout") == "120"
    assert "additionalModelRequestFields" not in converse["entrada"]
    normal = converse["entrada"]["inferenceConfig"]

    services.llamar("sis", "pregunta", profundo=True)
    assert _opcion(converse["cmd"], "--model-id") == "zai.profundo-ficticio"
    assert _opcion(converse["cmd"], "--cli-read-timeout") == "600"
    assert converse["timeout"] >= 600
    assert converse["entrada"]["additionalModelRequestFields"] == {
        "output_config": {"effort": "high"}
    }
    assert converse["entrada"]["inferenceConfig"]["maxTokens"] > normal["maxTokens"]


def test_sin_modelo_profundo_usa_el_de_las_preguntas(settings, converse):
    settings.AGENTE_BEDROCK_MODELO_PROFUNDO = ""
    services.llamar("sis", "pregunta", profundo=True)
    assert _opcion(converse["cmd"], "--model-id") == "zai.rapido-ficticio"


@pytest.mark.parametrize(
    ("modelo", "envia_temperatura"),
    [
        ("zai.glm-5", True),
        ("us.amazon.ergo-1.0", True),
        ("us.anthropic.claude-haiku-4-5-20251001-v1:0", True),
        ("us.anthropic.claude-opus-4-8", False),
        ("us.anthropic.claude-sonnet-5-6", False),
        ("global.anthropic.claude-haiku-5-5", False),
    ],
)
def test_temperatura_cero_salvo_en_los_modelos_que_la_rechazan(
    settings, converse, modelo, envia_temperatura
):
    settings.AGENTE_BEDROCK_MODELO = modelo
    services.llamar("sis", "pregunta")
    inferencia = converse["entrada"]["inferenceConfig"]
    assert inferencia.get("temperature") == (0 if envia_temperatura else None)


def test_una_respuesta_cortada_es_un_error_y_no_un_estudio_incompleto(converse):
    converse["salida"]["stopReason"] = "max_tokens"
    with pytest.raises(services.AgenteError, match="incompleta"):
        services.llamar("sis", "pregunta")


def test_otro_usuario_tiene_su_propia_cola(
    client, usuario_ficticio, django_user_model, modelo_doble
):
    otro = django_user_model.objects.create_user("otro_ficticio")
    otro.groups.add(Group.objects.get(name="Usuario"))
    client.force_login(usuario_ficticio)
    assert _pedir(client).status_code == 202
    client.force_login(otro)
    assert _pedir(client).status_code == 202
