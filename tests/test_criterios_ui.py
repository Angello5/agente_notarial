"""T038a–T038c: pantalla de criterios, reglas y compuestos (FR-035, FR-029, FR-034)."""

import pytest

from agente.models import Area, Membresia, Regla

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


def test_criterios_lista_solo_los_propios_y_abre_el_elegido(client, usuario_ficticio):
    legal, ajena = (
        Area.objects.create(nombre="Legal F"),
        Area.objects.create(nombre="Ajena F"),
    )
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    Regla.objects.create(titulo="Medio de pago F", descripcion="d", area=legal)
    Regla.objects.create(titulo="Secreta F", descripcion="d", area=ajena)
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/").content.decode()
    # La lista trae los criterios propios; la ficha abierta es Institucional.
    assert "Institucional" in html
    assert "Legal F" in html
    assert "Ajena F" not in html
    assert "Secreta F" not in html
    assert "Medio de pago F" not in html
    assert "Nuevo compuesto" not in html
    html = client.get(f"/agente/criterios/?criterio=area:{legal.id}").content.decode()
    assert "Medio de pago F" in html
    assert "Secreta F" not in html
    assert client.get(f"/agente/criterios/?criterio=area:{ajena.id}").status_code == 404


def test_criterios_dice_quien_edita_y_oculta_las_acciones(client, usuario_ficticio):
    Regla.objects.create(titulo="Comun F", descripcion="d")
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/").content.decode()
    assert "Solo un administrador puede editar sus reglas" in html
    assert "Nueva regla" not in html
    assert "Desactivar" not in html
    html = client.get("/agente/criterios/?criterio=personal").content.decode()
    assert "Puedes editar sus reglas" in html
    assert "Nueva regla" in html


def test_reglas_el_editor_se_abre_en_la_misma_pantalla(client, usuario_ficticio):
    client.force_login(usuario_ficticio)
    cerrado = client.get("/agente/reglas/?criterio=personal").content.decode()
    assert 'name="titulo"' not in cerrado
    abierto = client.get("/agente/reglas/?criterio=personal&nueva=1").content.decode()
    assert 'name="titulo"' in abierto
    assert "Agregar regla" in abierto
    # Un envío incompleto vuelve a la misma pantalla con el error en su campo.
    r = client.post("/agente/reglas/", {"criterio": "personal", "severidad": "alta"})
    assert r.status_code == 200
    assert "campo-error-texto" in r.content.decode()
    regla = Regla.objects.create(
        titulo="Mia F", descripcion="d", dueno=usuario_ficticio
    )
    html = client.get(
        f"/agente/reglas/?criterio=personal&anterior={regla.id}"
    ).content.decode()
    assert "Guardar versión nueva" in html
    assert 'value="Mia F"' in html


def test_reglas_se_ordenan_por_severidad(client, usuario_ficticio):
    for titulo, severidad in (("Baja F", "baja"), ("Alta F", "alta")):
        Regla.objects.create(
            titulo=titulo, descripcion="d", severidad=severidad, dueno=usuario_ficticio
        )
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/?criterio=personal").content.decode()
    assert html.index("Alta F") < html.index("Baja F")


def test_criterios_pestana_documentos_lista_solo_los_del_criterio(
    client, usuario_ficticio
):
    from agente.models import Fuente

    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    Fuente.objects.create(titulo="Guia F", area=legal, sha256="a" * 64)
    Fuente.objects.create(titulo="Comun F", sha256="b" * 64)
    client.force_login(usuario_ficticio)
    html = client.get(
        f"/agente/criterios/?criterio=area:{legal.id}&pestana=documentos"
    ).content.decode()
    assert "Guia F" in html
    assert "Comun F" not in html
    assert f"/agente/biblioteca/?criterio=area%3A{legal.id}" in html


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
    assert v2.reemplaza == v1
    assert v2.descripcion == "d2"
    client.post(f"/agente/reglas/{v2.id}/desactivar/", {"criterio": "personal"})
    assert not Regla.objects.filter(activa=True).exists()
    # Institucional: un usuario sin rol de administrador no puede.
    r = client.post("/agente/reglas/", {**datos, "criterio": "org"})
    assert r.status_code == 403
    assert not Regla.objects.filter(area=None, dueno=None).exists()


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


def test_criterios_pestana_normas_lista_las_de_institucional(client, usuario_ficticio):
    from agente.models import Fragmento, Fuente

    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    norma = Fuente.objects.create(
        titulo="Ley ficticia F",
        tipo=Fuente.NORMA,
        norma_id="LF-1",
        estado=Fuente.LISTA,
        sha256="a" * 64,
    )
    for i, vigente in enumerate((True, False)):
        Fragmento.objects.create(
            fuente=norma, orden=i, ubicacion=f"Art. {i}", texto="t", vigente=vigente
        )
    client.force_login(usuario_ficticio)
    html = client.get("/agente/criterios/").content.decode()
    assert "pestana=normas" in html
    html = client.get("/agente/criterios/?pestana=normas").content.decode()
    assert "Ley ficticia F" in html
    assert "1 de 2" in html
    # Las normas son de Institucional: un área no tiene esa pestaña.
    html = client.get(
        f"/agente/criterios/?criterio=area:{legal.id}&pestana=normas"
    ).content.decode()
    assert "pestana=normas" not in html
    assert "Ley ficticia F" not in html
