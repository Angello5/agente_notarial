"""SC-002: nadie ve un área ajena ni el espacio personal de otro."""

import pytest
from django.contrib.auth import get_user_model
from django.http import Http404

from agente.models import Area, Fuente, Membresia
from agente.services import criterios_de, q_criterio, q_visible

pytestmark = pytest.mark.django_db


@pytest.fixture
def escenario():
    crear = get_user_model().objects.create_user
    ana, beto = crear("ana_ficticia"), crear("beto_ficticio")
    legal, vehicular = (
        Area.objects.create(nombre="Legal F"),
        Area.objects.create(nombre="Vehicular F"),
    )
    Membresia.objects.create(usuario=ana, area=legal)
    Membresia.objects.create(usuario=beto, area=vehicular)
    fuentes = {
        "org": Fuente.objects.create(titulo="org", sha256="1"),
        "legal": Fuente.objects.create(titulo="legal", sha256="2", area=legal),
        "vehicular": Fuente.objects.create(
            titulo="vehicular", sha256="3", area=vehicular
        ),
        "ana": Fuente.objects.create(titulo="ana", sha256="4", dueno=ana),
        "beto": Fuente.objects.create(titulo="beto", sha256="5", dueno=beto),
    }
    return ana, legal, vehicular, fuentes


def _ver(usuario, criterio):
    return set(
        Fuente.objects.filter(q_criterio(usuario, criterio)).values_list(
            "titulo", flat=True
        )
    )


def test_cada_criterio_ve_lo_suyo_mas_organizacion(escenario):
    ana, legal, vehicular, _ = escenario
    assert _ver(ana, "org") == {"org"}
    assert _ver(ana, f"area:{legal.id}") == {"org", "legal"}
    assert _ver(ana, "personal") == {"org", "ana"}
    visibles = set(
        Fuente.objects.filter(q_visible(ana)).values_list("titulo", flat=True)
    )
    assert visibles == {"org", "legal", "ana"}


@pytest.mark.parametrize(
    "criterio", ["area:{vehicular}", "area:999999", "area:x", "otro", ""]
)
def test_area_ajena_o_criterio_invalido_es_404(escenario, criterio):
    ana, _, vehicular, _ = escenario
    clave = criterio.format(vehicular=vehicular.id)
    with pytest.raises(Http404):
        q_criterio(ana, clave)


def test_retirado_del_area_o_area_inactiva_deja_de_verla(escenario):
    ana, legal, _, _ = escenario
    criterio = f"area:{legal.id}"
    assert (f"area:{legal.id}", "Legal F", "area") in criterios_de(ana)
    legal.activa = False
    legal.save()
    with pytest.raises(Http404):
        q_criterio(ana, criterio)
    legal.activa = True
    legal.save()
    Membresia.objects.filter(usuario=ana).delete()
    with pytest.raises(Http404):
        q_criterio(ana, criterio)
    assert [c[0] for c in criterios_de(ana)] == ["org", "personal"]


def test_area_y_dueno_a_la_vez_no_se_permite(escenario):
    from django.db import IntegrityError

    ana, legal, _, _ = escenario
    with pytest.raises(IntegrityError):
        Fuente.objects.create(titulo="x", sha256="9", area=legal, dueno=ana)


def test_el_mismo_archivo_en_organizacion_no_se_duplica(escenario):
    from django.db import IntegrityError

    with pytest.raises(IntegrityError):
        Fuente.objects.create(titulo="copia", sha256="1")
