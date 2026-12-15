"""Worker de ingesta: indexa, marca la lectura y borra el original siempre (R5)."""

import os
import time

import pytest
from django.core.management import call_command
from django.test import override_settings

from agente.models import Fuente

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("e5_doble")]


def _pendiente(tmp_path, nombre="ficticio.pdf"):
    ruta = tmp_path / nombre
    ruta.write_bytes(b"%PDF-1.4 ficticio")
    return Fuente.objects.create(
        titulo=nombre, sha256=nombre, ruta_temporal=str(ruta)
    ), ruta


def test_indexa_por_articulo_y_borra_el_original(tmp_path, monkeypatch):
    texto = "Artículo 1.- Requisito ficticio uno.\nArtículo 2.- Requisito ficticio dos.\fPágina ficticia final."
    monkeypatch.setattr(
        "agente.services.extraccion.leer_con_calidad",
        lambda ruta, cache: {"texto": texto, "calidad": {"paginas": [1, 2]}},
    )
    fuente, ruta = _pendiente(tmp_path)
    call_command("procesar_fuentes")
    fuente.refresh_from_db()
    assert (fuente.estado, fuente.ruta_temporal, fuente.lectura_deficiente) == (
        Fuente.LISTA,
        "",
        True,
    )
    assert list(fuente.fragmentos.values_list("ubicacion", flat=True)) == [
        "Art. 1",
        "Art. 2",
        "pág. 2",
    ]
    assert not ruta.exists()


def test_si_la_extraccion_falla_queda_en_error_y_sin_temporal(tmp_path, monkeypatch):
    def falla(ruta, cache):
        raise RuntimeError("ilegible")

    monkeypatch.setattr("agente.services.extraccion.leer_con_calidad", falla)
    fuente, ruta = _pendiente(tmp_path)
    call_command("procesar_fuentes")
    fuente.refresh_from_db()
    assert (
        fuente.estado == Fuente.ERROR
        and not ruta.exists()
        and not fuente.fragmentos.exists()
    )


def test_reinicio_retoma_las_interrumpidas_y_limpia_huerfanos(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "agente.services.extraccion.leer_con_calidad",
        lambda ruta, cache: {"texto": "Texto ficticio.", "calidad": {"paginas": [1]}},
    )
    carpeta = tmp_path / "fuentes"
    carpeta.mkdir()
    fuente, _ = _pendiente(carpeta, "interrumpida.pdf")
    Fuente.objects.filter(pk=fuente.pk).update(estado=Fuente.PROCESANDO)
    viejo, nuevo = carpeta / "huerfano-viejo.pdf", carpeta / "huerfano-nuevo.pdf"
    viejo.write_bytes(b"x")
    nuevo.write_bytes(b"x")
    hace_dos_dias = time.time() - 2 * 86400
    os.utime(viejo, (hace_dos_dias, hace_dos_dias))
    # Servidor recién encendido: el reloj monotónico arranca cerca de cero.
    monkeypatch.setattr(time, "monotonic", lambda: 10.0)
    with override_settings(AGENTE_TEMP_DIR=tmp_path):
        call_command("procesar_fuentes")
    fuente.refresh_from_db()
    assert fuente.estado == Fuente.LISTA
    assert not viejo.exists() and nuevo.exists()
