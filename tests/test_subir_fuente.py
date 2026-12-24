"""US2: subir documentos a un criterio permitido (FR-005, FR-011, FR-025)."""

from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from agente.models import Area, Fuente, Membresia

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("activo")]
PDF = b"%PDF-1.4\n% documento ficticio\n"


@pytest.fixture
def activo():
    with override_settings(AGENTE_ACTIVO=True):
        yield


def _subir(client, criterio, nombre="checklist.pdf", contenido=PDF, confirmo=True):
    datos = {
        "criterio": criterio,
        "tipo": "checklist",
        "archivo": SimpleUploadedFile(nombre, contenido),
    }
    if confirmo:
        datos["confirmo_aviso"] = "1"
    return client.post("/agente/biblioteca/subir/", datos)


def test_sube_a_su_area_queda_pendiente_y_no_duplica(client, usuario_ficticio):
    legal = Area.objects.create(nombre="Legal F")
    Membresia.objects.create(usuario=usuario_ficticio, area=legal)
    client.force_login(usuario_ficticio)
    assert _subir(client, f"area:{legal.id}").status_code == 302
    f = Fuente.objects.get()
    assert (f.area, f.dueno, f.autor, f.estado, f.tipo) == (
        legal,
        None,
        usuario_ficticio,
        Fuente.PENDIENTE,
        "checklist",
    )
    assert Path(f.ruta_temporal).read_bytes() == PDF
    _subir(client, f"area:{legal.id}")
    assert Fuente.objects.count() == 1  # FR-011
    _subir(client, "personal", confirmo=False)  # mismo archivo, otro criterio: sí
    assert Fuente.objects.filter(dueno=usuario_ficticio).count() == 1
    pagina = client.get(
        f"/agente/biblioteca/?criterio=area:{legal.id}"
    ).content.decode()
    assert "checklist.pdf" in pagina
    assert "Pendiente" in pagina
    assert (
        client.get(f"/agente/biblioteca/{f.id}/estado/").json()["estado"] == "pendiente"
    )


def test_area_ajena_sin_aviso_o_firma_falsa_no_guardan(client, usuario_ficticio):
    vehicular = Area.objects.create(nombre="Vehicular F")
    client.force_login(usuario_ficticio)
    assert _subir(client, f"area:{vehicular.id}").status_code == 404
    _subir(client, "org", confirmo=False)  # FR-025
    _subir(client, "org", nombre="falso.pdf", contenido=b"no es un pdf")
    _subir(client, "org", nombre="virus.exe", contenido=b"MZ")
    assert not Fuente.objects.exists()
    assert (
        client.get(f"/agente/biblioteca/?criterio=area:{vehicular.id}").status_code
        == 404
    )
