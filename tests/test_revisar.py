"""T036: revisar un documento con las reglas del criterio (FR-030, FR-031)."""

import json

import pytest
from django.test import override_settings

from agente import services
from agente.models import Hallazgo, Regla, Revision

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]

MINUTA = "CLÁUSULA TERCERA: el precio de S/ 300,000 se pagará en efectivo a la firma."


def _doble(respuesta, visto):
    def llamar(sistema, prompt):
        visto.update(sistema=sistema, prompt=prompt)
        return respuesta

    return llamar


def test_revisar_guarda_hallazgos_validados_y_no_el_documento(
    usuario_ficticio, monkeypatch
):
    regla = Regla.objects.create(
        titulo="Medio de pago",
        descripcion="Si el precio supera el umbral, exigir medio de pago bancarizado.",
        severidad=Regla.ALTA,
        dueno=usuario_ficticio,
    )
    Regla.objects.create(titulo="Institucional", descripcion="otra", severidad="baja")
    visto = {}
    respuesta = json.dumps(
        [
            {
                "regla": regla.id,
                "cita": "se pagará en efectivo",
                "explicacion": "Ley 28194.",
            },
            {"regla": regla.id, "cita": "texto que no existe", "explicacion": "x"},
        ]
    )
    monkeypatch.setattr(services, "llamar", _doble(respuesta, visto))
    revision = services.revisar(
        usuario_ficticio, "personal", [{"nombre": "minuta.docx", "texto": MINUTA}]
    )
    assert "Regla %d" % regla.id in visto["prompt"]
    assert "Institucional" not in visto["prompt"]  # solo el criterio elegido
    [h] = revision.hallazgos.all()
    assert (h.regla, h.severidad, h.cita) == (regla, "alta", "se pagará en efectivo")
    guardado = Revision.objects.get()
    assert guardado.reglas == [regla.id] and guardado.dueno == usuario_ficticio
    assert MINUTA not in json.dumps(list(Revision.objects.values()), default=str)


def test_criterio_sin_reglas_avisa_sin_llamar_al_modelo(usuario_ficticio, monkeypatch):
    monkeypatch.setattr(services, "llamar", lambda *a: pytest.fail("no debe llamar"))
    with pytest.raises(services.AgenteError, match="reglas"):
        services.revisar(usuario_ficticio, "personal", [{"nombre": "a", "texto": "b"}])
    assert not Hallazgo.objects.exists()


@override_settings(AGENTE_ACTIVO=True)
def test_ruta_revisar_devuelve_hallazgos_con_su_regla(
    client, usuario_ficticio, monkeypatch
):
    regla = Regla.objects.create(
        titulo="Medio de pago",
        descripcion="d",
        severidad="alta",
        dueno=usuario_ficticio,
    )
    respuesta = json.dumps(
        [{"regla": regla.id, "cita": "en efectivo", "explicacion": "e"}]
    )
    monkeypatch.setattr(services, "llamar", _doble(respuesta, {}))
    client.force_login(usuario_ficticio)
    r = client.post(
        "/agente/revisar/",
        json.dumps(
            {"criterio": "personal", "documentos": [{"nombre": "m", "texto": MINUTA}]}
        ),
        content_type="application/json",
    )
    assert r.status_code == 200, r.content
    [h] = r.json()["hallazgos"]
    assert (
        h["regla"] == "Medio de pago"
        and h["severidad"] == "alta"
        and h["criterio"] == "Personal"
    )
