"""FR-037: el chat explica los hallazgos de una revisión propia, sin cambiarlos."""

import json

import pytest
from django.contrib.auth.models import Group

from agente import services
from agente.models import Hallazgo, Regla, Revision

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]

MINUTA = "CLÁUSULA TERCERA: el precio de S/ 300,000 se pagará en efectivo a la firma."


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


@pytest.fixture
def revision(usuario_ficticio):
    regla = Regla.objects.create(
        titulo="Medio de pago F",
        descripcion="Exigir medio de pago bancarizado.",
        severidad=Regla.ALTA,
        dueno=usuario_ficticio,
    )
    revision = Revision.objects.create(
        usuario=usuario_ficticio,
        dueno=usuario_ficticio,
        documento_titulo="minuta_ficticia.docx",
        documento_sha256="0" * 64,
        reglas=[regla.id],
    )
    Hallazgo.objects.create(
        revision=revision,
        regla=regla,
        severidad=regla.severidad,
        cita="se pagará en efectivo",
        explicacion="No indica medio de pago.",
        sustento=[{"fragmento_id": 1, "titulo": "Norma F", "ubicacion": "Art. 4"}],
    )
    return revision


def _preguntar(client, **datos):
    return client.post(
        "/agente/preguntar/", json.dumps(datos), content_type="application/json"
    )


def test_el_bloque_lleva_regla_severidad_cita_motivo_y_sustento(revision):
    bloque = services.bloque_hallazgos(revision)
    for dato in (
        "Hallazgo 1",
        "severidad alta",
        "Medio de pago F. Exigir medio de pago bancarizado.",
        "«se pagará en efectivo»",
        "No indica medio de pago.",
        "Norma F, Art. 4",
    ):
        assert dato in bloque


def test_el_bloque_no_falla_si_la_regla_ya_no_existe(revision):
    Regla.objects.all().delete()
    assert "Regla: (eliminada)" in services.bloque_hallazgos(revision)


def test_consultar_envia_los_hallazgos_y_pide_no_retirarlos(monkeypatch):
    visto = {}

    def llamar(sistema, prompt):
        visto["prompt"] = prompt
        return "Respuesta ficticia"

    monkeypatch.setattr(services, "llamar", llamar)
    services.consultar("¿Por qué se marcó?", hallazgos="Hallazgo 1 ficticio")
    assert "HALLAZGOS DE LA REVISIÓN" in visto["prompt"]
    assert "Hallazgo 1 ficticio" in visto["prompt"]
    assert "lo decide el abogado" in visto["prompt"]
    services.consultar("Pregunta sin revisión")
    assert "HALLAZGOS DE LA REVISIÓN" not in visto["prompt"]


def test_preguntar_con_una_revision_propia_envia_sus_hallazgos(
    client, usuario_ficticio, revision, monkeypatch
):
    visto = {}

    def falso(pregunta, documentos, historial, fragmentos="", hallazgos=""):
        visto["hallazgos"] = hallazgos
        return "Explicación ficticia", []

    monkeypatch.setattr("agente.views.consultar", falso)
    client.force_login(usuario_ficticio)
    r = _preguntar(client, pregunta="¿Por qué se marcó?", revision=revision.id)
    assert r.status_code == 200, r.content
    assert "«se pagará en efectivo»" in visto["hallazgos"]
    _preguntar(client, pregunta="Otra pregunta ficticia")
    assert visto["hallazgos"] == ""


def test_preguntar_con_una_revision_ajena_es_404_y_no_llama_al_modelo(
    client, revision, django_user_model, monkeypatch
):
    otro = django_user_model.objects.create_user("otro_ficticio")
    otro.groups.add(Group.objects.get(name="Usuario"))
    monkeypatch.setattr(
        "agente.views.consultar", lambda *a, **k: pytest.fail("no debía consultar")
    )
    client.force_login(otro)
    r = _preguntar(client, pregunta="¿Por qué se marcó?", revision=revision.id)
    assert r.status_code == 404


def test_la_ruta_revisar_devuelve_el_id_de_la_revision(
    client, usuario_ficticio, monkeypatch
):
    regla = Regla.objects.create(
        titulo="Medio de pago F", descripcion="d", dueno=usuario_ficticio
    )
    respuesta = json.dumps([{"regla": regla.id, "cita": "se pagará en efectivo"}])
    monkeypatch.setattr(services, "llamar", lambda sistema, prompt: respuesta)
    client.force_login(usuario_ficticio)
    r = client.post(
        "/agente/revisar/",
        json.dumps(
            {
                "criterio": "personal",
                "documentos": [{"nombre": "minuta_ficticia.docx", "texto": MINUTA}],
            }
        ),
        content_type="application/json",
    )
    assert r.status_code == 200, r.content
    assert r.json()["revision"] == Revision.objects.get().id
