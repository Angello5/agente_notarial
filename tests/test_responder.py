"""US1: preguntar dentro de un criterio. Las citas y los permisos los decide el servidor."""

import json

import pytest
from django.contrib.auth.models import Group
from django.test import override_settings

from agente import services
from agente.models import Area, Fuente, Membresia
from tests.conftest import vector_ficticio

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]


def _fuente(titulo, textos, **criterio):
    f = Fuente.objects.create(
        titulo=titulo, sha256=titulo, estado=Fuente.LISTA, **criterio
    )
    services.guardar_fragmentos(
        f, [(f"pág. {i}", t, True, "") for i, t in enumerate(textos, 1)]
    )
    return f


@pytest.fixture
def banco(usuario_ficticio, django_user_model):
    legal, vehicular = (
        Area.objects.create(nombre="Legal F"),
        Area.objects.create(nombre="Vehicular F"),
    )
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    otro = django_user_model.objects.create_user("otro_ficticio")
    otro.groups.add(Group.objects.get(name="Usuario"))
    _fuente("Checklist org", ["requisitos de la compraventa ficticia"])
    _fuente(
        "Checklist legal",
        ["requisitos de la compraventa ficticia en legal"],
        area=legal,
    )
    _fuente(
        "Checklist vehicular",
        ["requisitos de la compraventa ficticia vehicular"],
        area=vehicular,
    )
    _fuente(
        "Notas de otro", ["requisitos de la compraventa ficticia de otro"], dueno=otro
    )
    retirada = _fuente("Retirada", ["requisitos de la compraventa ficticia retirada"])
    retirada.revision = Fuente.RETIRADO
    retirada.save()
    return legal, vehicular, otro


def _preguntar(client, **datos):
    return client.post(
        "/agente/preguntar/", json.dumps(datos), content_type="application/json"
    )


@override_settings(AGENTE_ACTIVO=True)
def test_solo_envia_fragmentos_del_criterio_y_valida_citas(
    client, usuario_ficticio, banco, monkeypatch
):
    legal, _, _ = banco
    visto = {}

    def falso(pregunta, documentos, historial, fragmentos="", hallazgos=""):
        visto["fragmentos"] = fragmentos
        return "Se requiere lo indicado [F1] y también [F7].", []

    monkeypatch.setattr("agente.views.consultar", falso)
    client.force_login(usuario_ficticio)
    r = _preguntar(
        client, pregunta="requisitos de la compraventa", criterio=f"area:{legal.id}"
    )
    assert r.status_code == 200, r.content
    titulos = {
        linea.split("] ")[1].split(" · ")[0]
        for linea in visto["fragmentos"].splitlines()
        if linea.startswith("[F")
    }
    assert titulos == {"Checklist org", "Checklist legal"}
    datos = r.json()
    assert datos["respuesta"] == "Se requiere lo indicado [F1] y también."
    assert [c["n"] for c in datos["citas"]] == [1]
    fragmento = client.get(
        f"/agente/fragmento/{datos['citas'][0]['fragmento_id']}/"
    ).json()
    assert fragmento["titulo"] in titulos
    assert fragmento["vigente"] is True


@override_settings(AGENTE_ACTIVO=True)
def test_sin_marcas_avisa_sin_respaldo(client, usuario_ficticio, banco, monkeypatch):
    monkeypatch.setattr(
        "agente.views.consultar", lambda *a, **k: ("Respuesta sin citas.", [])
    )
    client.force_login(usuario_ficticio)
    r = _preguntar(client, pregunta="requisitos de la compraventa", criterio="org")
    assert "sin respaldo" in r.json()["aviso"].lower()


@override_settings(AGENTE_ACTIVO=True)
def test_area_ajena_es_404_y_no_llama_al_modelo(client, banco, monkeypatch):
    legal, vehicular, otro = banco
    monkeypatch.setattr(
        "agente.views.consultar", lambda *a, **k: pytest.fail("no debía consultar")
    )
    client.force_login(otro)
    assert (
        _preguntar(
            client, pregunta="requisitos", criterio=f"area:{legal.id}"
        ).status_code
        == 404
    )
    ajeno = Fuente.objects.get(titulo="Checklist vehicular").fragmentos.get()
    assert client.get(f"/agente/fragmento/{ajeno.id}/").status_code == 404


def test_vector_ficticio_parecido():
    assert (
        float(
            vector_ficticio("compraventa ficticia")
            @ vector_ficticio("compraventa ficticia legal")
        )
        > 0.5
    )


def test_lo_propio_del_criterio_no_se_ahoga_entre_las_normas(usuario_ficticio, banco):
    legal, _, _ = banco
    _fuente("Normas org", ["requisitos de la compraventa ficticia"] * 12)
    _fuente("Guia legal", ["tema interno distinto del area"], area=legal)
    titulos = [
        f.fuente.titulo
        for f in services.buscar(
            usuario_ficticio, f"area:{legal.id}", "requisitos de la compraventa"
        )
    ]
    assert "Guia legal" in titulos
    assert len(titulos) == services.MAX_FRAGMENTOS
