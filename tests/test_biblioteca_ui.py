"""Biblioteca: documentos por criterio y normas de Institucional (FR-036)."""

import pytest

from agente.models import Area, Fragmento, Fuente, Membresia

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


def _norma(titulo, norma_id, vigentes=(True,)):
    norma = Fuente.objects.create(
        titulo=titulo,
        tipo=Fuente.NORMA,
        norma_id=norma_id,
        estado=Fuente.LISTA,
        sha256=norma_id.ljust(64, "0"),
    )
    for i, vigente in enumerate(vigentes):
        Fragmento.objects.create(
            fuente=norma, orden=i, ubicacion=f"Art. {i}", texto="t", vigente=vigente
        )
    return norma


def test_institucional_muestra_sus_documentos_y_sus_normas(client, usuario_ficticio):
    Fuente.objects.create(titulo="Guia comun F", sha256="a" * 64)
    _norma("Ley ficticia F", "LF-1", vigentes=(True, True, False))
    client.force_login(usuario_ficticio)
    documentos = client.get("/agente/biblioteca/").content.decode()
    assert "Guia comun F" in documentos
    assert "Ley ficticia F" not in documentos
    normas = client.get("/agente/biblioteca/?pestana=normas").content.decode()
    assert "Ley ficticia F" in normas
    assert "Guia comun F" not in normas
    assert "2 de 3" in normas  # artículos vigentes de la norma


def test_un_criterio_propio_lista_lo_suyo_y_remite_a_institucional(
    client, usuario_ficticio
):
    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    Fuente.objects.create(titulo="Guia legal F", area=legal, sha256="a" * 64)
    Fuente.objects.create(titulo="Guia comun F", sha256="b" * 64, estado=Fuente.LISTA)
    _norma("Ley ficticia F", "LF-1")
    client.force_login(usuario_ficticio)
    html = client.get(f"/agente/biblioteca/?criterio=area:{legal.id}").content.decode()
    assert "Guia legal F" in html
    assert "Guia comun F" not in html
    assert "1 documento y 1 norma" in html
    assert 'href="/agente/biblioteca/?criterio=org"' in html
    # Las normas solo se listan en Institucional.
    html = client.get(
        f"/agente/biblioteca/?criterio=area:{legal.id}&pestana=normas"
    ).content.decode()
    assert "Ley ficticia F" not in html


def test_el_formulario_de_subida_se_abre_al_pedirlo(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    assert 'name="archivo"' not in client.get("/agente/biblioteca/").content.decode()
    html = client.get("/agente/biblioteca/?subir=1").content.decode()
    assert 'name="archivo"' in html
    assert 'name="confirmo_aviso"' in html
    # Un envío sin archivo vuelve con el formulario abierto.
    r = client.post("/agente/biblioteca/subir/", {"criterio": "org"})
    assert r.status_code == 302
    assert "subir=1" in r["Location"]


def test_la_busqueda_filtra_por_titulo(client, usuario_ficticio):
    Fuente.objects.create(titulo="Guia de poderes F", sha256="a" * 64)
    Fuente.objects.create(titulo="Modelo de minuta F", sha256="b" * 64)
    client.force_login(usuario_ficticio)
    html = client.get("/agente/biblioteca/?q=poderes").content.decode()
    assert "Guia de poderes F" in html
    assert "Modelo de minuta F" not in html
