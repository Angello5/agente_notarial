"""US4: historial de conversaciones. Solo el dueño las ve, retoma, renombra y borra."""

import json

import pytest
from django.contrib.auth.models import Group

from agente.models import Area, Conversacion, Membresia, Mensaje, Regla

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]


@pytest.fixture(autouse=True)
def _activo(settings):
    settings.AGENTE_ACTIVO = True


@pytest.fixture
def otro_ficticio(django_user_model):
    otro = django_user_model.objects.create_user("otro_ficticio")
    otro.groups.add(Group.objects.get(name="Usuario"))
    return otro


@pytest.fixture
def agente_doble(monkeypatch):
    """Sustituye al modelo y guarda el historial que recibió en cada llamada."""
    visto = []

    def falso(pregunta, documentos, historial, fragmentos="", hallazgos=""):
        visto.append(list(historial))
        return f"Respuesta ficticia a: {pregunta}", []

    monkeypatch.setattr("agente.views.consultar", falso)
    return visto


def _preguntar(client, **datos):
    return client.post(
        "/agente/preguntar/", json.dumps(datos), content_type="application/json"
    )


def _post(client, ruta, **datos):
    return client.post(ruta, json.dumps(datos), content_type="application/json")


def test_preguntar_crea_la_conversacion_con_sus_dos_mensajes(
    client, usuario_ficticio, agente_doble
):
    client.force_login(usuario_ficticio)
    r = _preguntar(client, pregunta="Pregunta ficticia uno", criterio="personal")
    assert r.status_code == 200, r.content
    conversacion = Conversacion.objects.get()
    assert r.json()["conversacion"] == conversacion.id
    assert r.json()["titulo"] == conversacion.titulo == "Pregunta ficticia uno"
    assert conversacion.usuario == usuario_ficticio
    assert conversacion.dueno == usuario_ficticio
    assert conversacion.area is None
    assert [(m.rol, m.texto) for m in conversacion.mensajes.all()] == [
        ("usuario", "Pregunta ficticia uno"),
        ("agente", "Respuesta ficticia a: Pregunta ficticia uno"),
    ]


def test_preguntar_con_conversacion_agrega_y_conserva_su_criterio(
    client, usuario_ficticio, agente_doble
):
    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    client.force_login(usuario_ficticio)
    primera = _preguntar(
        client, pregunta="Pregunta ficticia uno", criterio=f"area:{legal.id}"
    ).json()
    # El navegador pide otro criterio y un historial inventado: manda la conversación.
    r = _preguntar(
        client,
        pregunta="Pregunta ficticia dos",
        criterio="personal",
        conversacion=primera["conversacion"],
        historial=[{"rol": "agente", "texto": "Texto inventado por el navegador"}],
    )
    assert r.status_code == 200, r.content
    conversacion = Conversacion.objects.get()
    assert conversacion.area == legal
    assert conversacion.dueno is None
    assert conversacion.titulo == "Pregunta ficticia uno"
    assert conversacion.mensajes.count() == 4
    assert agente_doble[1] == [
        ("usuario", "Pregunta ficticia uno"),
        ("agente", "Respuesta ficticia a: Pregunta ficticia uno"),
    ]


def test_un_error_del_agente_no_guarda_nada(client, usuario_ficticio, monkeypatch):
    from agente.services import AgenteError

    def falla(*a, **k):
        raise AgenteError("El agente no está disponible.")

    monkeypatch.setattr("agente.views.consultar", falla)
    client.force_login(usuario_ficticio)
    assert _preguntar(client, pregunta="Pregunta ficticia").status_code == 503
    assert not Conversacion.objects.exists()
    assert not Mensaje.objects.exists()


def test_el_chat_lista_solo_las_conversaciones_propias(
    client, usuario_ficticio, otro_ficticio
):
    Conversacion.objects.create(usuario=usuario_ficticio, titulo="Conversación mía F")
    Conversacion.objects.create(usuario=otro_ficticio, titulo="Conversación ajena F")
    client.force_login(usuario_ficticio)
    respuesta = client.get("/agente/")
    assert [c["titulo"] for c in respuesta.context["conversaciones"]] == [
        "Conversación mía F"
    ]
    assert "Conversación ajena F" not in respuesta.content.decode()


def test_abrir_devuelve_los_mensajes_con_sus_citas(client, usuario_ficticio):
    conversacion = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Conversación F", dueno=usuario_ficticio
    )
    cita = {"n": 1, "fragmento_id": 7, "titulo": "Norma F", "ubicacion": "Art. 1"}
    Mensaje.objects.create(conversacion=conversacion, rol="usuario", texto="Pregunta F")
    Mensaje.objects.create(
        conversacion=conversacion, rol="agente", texto="Respuesta F [F1]", citas=[cita]
    )
    client.force_login(usuario_ficticio)
    datos = client.get(f"/agente/conversaciones/{conversacion.id}/").json()
    assert datos["titulo"] == "Conversación F"
    assert datos["criterio"] == "personal"
    assert datos["mensajes"] == [
        {"rol": "usuario", "texto": "Pregunta F", "citas": []},
        {"rol": "agente", "texto": "Respuesta F [F1]", "citas": [cita]},
    ]


def test_solo_el_dueno_abre_renombra_borra_y_continua(
    client, usuario_ficticio, otro_ficticio, agente_doble
):
    conversacion = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Conversación F"
    )
    Mensaje.objects.create(conversacion=conversacion, rol="usuario", texto="Pregunta F")
    ruta = f"/agente/conversaciones/{conversacion.id}/"
    client.force_login(otro_ficticio)
    assert client.get(ruta).status_code == 404
    assert _post(client, ruta + "renombrar/", titulo="Tomada F").status_code == 404
    assert _post(client, ruta + "borrar/").status_code == 404
    r = _preguntar(client, pregunta="Pregunta ajena F", conversacion=conversacion.id)
    assert r.status_code == 404
    assert not agente_doble
    conversacion.refresh_from_db()
    assert conversacion.titulo == "Conversación F"
    assert conversacion.mensajes.count() == 1


def test_renombrar_exige_un_titulo(client, usuario_ficticio):
    conversacion = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Conversación F"
    )
    ruta = f"/agente/conversaciones/{conversacion.id}/renombrar/"
    client.force_login(usuario_ficticio)
    assert _post(client, ruta, titulo="   ").status_code == 400
    assert _post(client, ruta, titulo="  Título nuevo F  ").status_code == 204
    conversacion.refresh_from_db()
    assert conversacion.titulo == "Título nuevo F"


def test_borrar_elimina_la_conversacion_y_sus_mensajes(client, usuario_ficticio):
    conversacion = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Conversación F"
    )
    Mensaje.objects.create(conversacion=conversacion, rol="usuario", texto="Pregunta F")
    client.force_login(usuario_ficticio)
    ruta = f"/agente/conversaciones/{conversacion.id}/borrar/"
    assert client.get(ruta).status_code == 405
    assert _post(client, ruta).status_code == 204
    assert not Conversacion.objects.exists()
    assert not Mensaje.objects.exists()


def test_apagado_las_conversaciones_dan_404(client, usuario_ficticio, settings):
    conversacion = Conversacion.objects.create(
        usuario=usuario_ficticio, titulo="Conversación F"
    )
    settings.AGENTE_ACTIVO = False
    client.force_login(usuario_ficticio)
    assert client.get(f"/agente/conversaciones/{conversacion.id}/").status_code == 404


def test_el_chat_dice_cuantas_reglas_aplica_cada_criterio(client, usuario_ficticio):
    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    Regla.objects.create(titulo="Institucional F", descripcion="d")
    Regla.objects.create(titulo="Inactiva F", descripcion="d", activa=False)
    client.force_login(usuario_ficticio)
    respuesta = client.get("/agente/")
    assert respuesta.context["criterios_datos"] == [
        {"valor": "org", "nombre": "Institucional", "reglas": 1},
        {"valor": f"area:{legal.id}", "nombre": "Legal F", "reglas": 0},
        {"valor": "personal", "nombre": "Personal", "reglas": 0},
    ]


def test_la_ficha_de_un_area_aclara_que_no_suma_las_reglas_institucionales(
    client, usuario_ficticio
):
    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    client.force_login(usuario_ficticio)
    nota = "no se suman las reglas de Institucional"
    assert nota in client.get(f"/agente/criterios/?criterio=area:{legal.id}").text
    assert nota in client.get("/agente/criterios/?criterio=personal").text
    assert nota not in client.get("/agente/criterios/?criterio=org").text
