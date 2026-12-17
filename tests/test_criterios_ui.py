"""T038a–T038c: pantalla de criterios, reglas y compuestos (FR-035, FR-029, FR-034)."""

import pytest

from agente.models import Area, Membresia, Regla

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


def test_criterios_muestra_solo_los_propios_con_ejemplos_de_reglas(
    client, usuario_ficticio
):
    legal, ajena = (
        Area.objects.create(nombre="Legal F"),
        Area.objects.create(nombre="Ajena F"),
    )
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    Regla.objects.create(titulo="Medio de pago F", descripcion="d", area=legal)
    Regla.objects.create(titulo="Secreta F", descripcion="d", area=ajena)
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/").content.decode()
    assert "Institucional" in html and "Legal F" in html and "Medio de pago F" in html
    assert "Ajena F" not in html and "Secreta F" not in html
    assert "Nuevo compuesto" not in html


def test_reglas_crear_editar_y_desactivar(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    datos = {
        "criterio": "personal",
        "titulo": "Pago F",
        "descripcion": "d",
        "severidad": "alta",
    }
    assert client.post("/agente/reglas/", datos).status_code == 302
    v1 = Regla.objects.get()
    client.post("/agente/reglas/", {**datos, "descripcion": "d2", "anterior": v1.id})
    v2 = Regla.objects.get(activa=True)
    assert v2.reemplaza == v1 and v2.descripcion == "d2"
    client.post(f"/agente/reglas/{v2.id}/desactivar/", {"criterio": "personal"})
    assert not Regla.objects.filter(activa=True).exists()
    # Institucional: un usuario sin rol de administrador no puede.
    r = client.post("/agente/reglas/", {**datos, "criterio": "org"})
    assert (
        r.status_code == 403
        and not Regla.objects.filter(area=None, dueno=None).exists()
    )


def test_compuesto_solo_para_administradores(
    client, usuario_ficticio, administrador_ficticio
):
    regla = Regla.objects.create(
        titulo="Mia F", descripcion="d", dueno=usuario_ficticio
    )
    client.force_login(usuario_ficticio)
    assert client.get("/agente/criterios/compuesto/nuevo/").status_code == 403
    client.force_login(administrador_ficticio)
    html = client.get("/agente/criterios/compuesto/nuevo/").content.decode()
    assert "Mia F" in html
    r = client.post(
        "/agente/criterios/compuesto/nuevo/",
        {
            "nombre": "Inmuebles F",
            "reglas": [regla.id],
            "usuarios": [usuario_ficticio.id],
        },
    )
    assert r.status_code == 302
    compuesto = Area.objects.get(nombre="Inmuebles F", tipo=Area.COMPUESTO)
    assert compuesto.reglas.get().copiada_de == regla
    assert compuesto.membresias.filter(usuario=usuario_ficticio).exists()


def test_el_menu_agrupa_las_pantallas_del_agente(client, usuario_ficticio, settings):
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/").content.decode()
    assert 'aria-label="Agente"' in html
    for ruta in ("/agente/", "/agente/criterios/", "/agente/biblioteca/"):
        assert f'href="{ruta}"' in html
    from django.test import RequestFactory

    from agente.contexto import menu

    settings.AGENTE_ACTIVO = False  # apagado: el menú no lo muestra
    pedido = RequestFactory().get("/")
    pedido.user = usuario_ficticio
    assert menu(pedido)["agente_menu"] is False


def test_la_portada_del_chat_cuenta_solo_articulos_vigentes(client, usuario_ficticio):
    from agente.models import Fragmento, Fuente

    norma = Fuente.objects.create(
        titulo="Ley ficticia", tipo=Fuente.NORMA, norma_id="LF-1", estado=Fuente.LISTA
    )
    for i, vigente in enumerate([True, True, False]):
        Fragmento.objects.create(
            fuente=norma, orden=i, ubicacion=f"Art. {i}", texto="t", vigente=vigente
        )
    client.force_login(usuario_ficticio)
    html = client.get("/agente/").content.decode()
    assert "2 artículos vigentes de 1 norma nacional." in html
