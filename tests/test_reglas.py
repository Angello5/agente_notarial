"""T032: reglas por criterio (FR-029, FR-030, FR-032) y compuestos (FR-034)."""

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied

from agente import services
from agente.models import Area, Membresia, Regla

pytestmark = pytest.mark.django_db


def _regla(titulo, **criterio):
    return Regla.objects.create(
        titulo=titulo,
        descripcion=f"{titulo} ficticia",
        severidad=Regla.ALTA,
        **criterio,
    )


@pytest.fixture
def legal(usuario_ficticio):
    area = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=area)
    return area


def test_revision_usa_solo_las_reglas_del_criterio_elegido(usuario_ficticio, legal):
    _regla("Institucional")
    _regla("De legal", area=legal)
    _regla("Mia", dueno=usuario_ficticio)
    inactiva = _regla("Vieja", area=legal)
    inactiva.activa = False
    inactiva.save()
    titulos = lambda c: [r.titulo for r in services.reglas_para(usuario_ficticio, c)]  # noqa: E731
    assert titulos("org") == ["Institucional"]
    assert titulos(f"area:{legal.id}") == ["De legal"]
    assert titulos("personal") == ["Mia"]


def test_editar_crea_version_nueva_y_desactiva_la_anterior(usuario_ficticio):
    v1 = services.guardar_regla(
        usuario_ficticio,
        "personal",
        {"titulo": "Pago", "descripcion": "a", "severidad": "alta"},
    )
    v2 = services.guardar_regla(
        usuario_ficticio,
        "personal",
        {"titulo": "Pago", "descripcion": "b", "severidad": "media"},
        anterior=v1,
    )
    v1.refresh_from_db()
    assert not v1.activa
    assert v2.activa
    assert v2.reemplaza == v1
    assert v2.dueno == usuario_ficticio


def test_solo_responsable_admin_o_dueno_editan(
    usuario_ficticio, administrador_ficticio, legal
):
    datos = {"titulo": "R", "descripcion": "d", "severidad": "baja"}
    for criterio in ("org", f"area:{legal.id}"):
        with pytest.raises(PermissionDenied):
            services.guardar_regla(usuario_ficticio, criterio, datos)
    Membresia.objects.filter(area=legal).update(responsable=True)
    assert (
        services.guardar_regla(usuario_ficticio, f"area:{legal.id}", datos).area
        == legal
    )
    assert services.guardar_regla(administrador_ficticio, "org", datos).area is None


def test_compuesto_copia_reglas_personales_y_asigna_usuarios(
    usuario_ficticio, administrador_ficticio, django_user_model
):
    otro = django_user_model.objects.create_user("otra_ficticia")
    otro.groups.add(Group.objects.get(name="Usuario"))
    mia, suya = (
        _regla("Penalidad", dueno=usuario_ficticio),
        _regla("Cesion", dueno=otro),
    )
    compuesto = services.crear_compuesto(
        administrador_ficticio, "Revisión inmuebles F", [mia.id, suya.id], [otro]
    )
    assert compuesto.tipo == Area.COMPUESTO
    copias = services.reglas_para(otro, f"area:{compuesto.id}")
    assert sorted(r.copiada_de_id for r in copias) == sorted([mia.id, suya.id])
    # La copia no cambia si el dueño edita su regla personal.
    services.guardar_regla(
        usuario_ficticio,
        "personal",
        {"titulo": "Otra", "descripcion": "c", "severidad": "baja"},
        anterior=mia,
    )
    assert {r.titulo for r in services.reglas_para(otro, f"area:{compuesto.id}")} == {
        "Penalidad",
        "Cesion",
    }
    # Quien no fue asignado no lo usa.
    with pytest.raises(Exception):
        services.reglas_para(usuario_ficticio, f"area:{compuesto.id}")


def test_compuesto_solo_lo_crea_un_admin_y_solo_con_reglas_personales(
    usuario_ficticio, administrador_ficticio
):
    mia = _regla("Mia", dueno=usuario_ficticio)
    with pytest.raises(PermissionDenied):
        services.crear_compuesto(usuario_ficticio, "X", [mia.id], [])
    institucional = _regla("Inst")
    with pytest.raises(ValueError):
        services.crear_compuesto(administrador_ficticio, "X", [institucional.id], [])
