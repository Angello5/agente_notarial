"""Registro de consultas: los administradores ven quién usó el agente, sin contenido."""

import pytest

from agente.models import ConsultaAgente


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


def test_el_administrador_ve_el_registro_sin_contenido(
    client, administrador_ficticio, usuario_ficticio
):
    ConsultaAgente.objects.create(
        usuario=usuario_ficticio, adjuntos=2, proveedor="bedrock", ok=True, segundos=7
    )
    ConsultaAgente.objects.create(
        usuario=usuario_ficticio, adjuntos=0, proveedor="bedrock", ok=False, segundos=1
    )
    client.force_login(administrador_ficticio)
    r = client.get("/agente/registro/")
    assert r.status_code == 200
    html = r.content.decode()
    assert html.count("usuario_ficticio") == 2
    assert "Con error" in html
    assert "7 s" in html
    assert r.context["consultas"][0].ok is False  # la más reciente primero


def test_el_usuario_no_ve_el_registro_ni_su_enlace(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    assert client.get("/agente/registro/").status_code == 403
    assert 'href="/agente/registro/"' not in client.get("/agente/").content.decode()


def test_el_menu_del_administrador_enlaza_el_registro(client, administrador_ficticio):
    client.force_login(administrador_ficticio)
    assert 'href="/agente/registro/"' in client.get("/agente/").content.decode()
