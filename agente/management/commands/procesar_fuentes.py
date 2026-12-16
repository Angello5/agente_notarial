"""Worker de ingesta (R5): toma las fuentes pendientes una a una, las indexa y borra
el original. Con --continuo queda escuchando; es el servicio que lanza iniciar.ps1."""

import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from agente import services
from agente.models import Fuente

ESPERA = 3  # segundos entre revisiones de la cola
HUERFANOS = 24 * 3600  # temporales sin fuente que los use


def siguiente():
    with transaction.atomic():
        fuente = (
            Fuente.objects.select_for_update(skip_locked=True)
            .filter(estado=Fuente.PENDIENTE)
            .order_by("id")
            .first()
        )
        if fuente:
            fuente.estado = Fuente.PROCESANDO
            fuente.save(update_fields=["estado"])
    return fuente


def limpiar_huerfanos():
    carpeta = settings.AGENTE_TEMP_DIR / "fuentes"
    usados = set(
        Fuente.objects.exclude(ruta_temporal="").values_list("ruta_temporal", flat=True)
    )
    limite = time.time() - HUERFANOS
    for ruta in carpeta.glob("*") if carpeta.is_dir() else ():
        if str(ruta) not in usados and ruta.stat().st_mtime < limite:
            ruta.unlink(missing_ok=True)


class Command(BaseCommand):
    help = "Indexa las fuentes subidas pendientes (con --continuo, sin terminar)."

    def add_arguments(self, parser):
        parser.add_argument("--continuo", action="store_true")

    def handle(self, continuo, **_):
        # Si el worker se cortó a mitad, la fuente vuelve a la cola (su archivo sigue ahí).
        Fuente.objects.filter(estado=Fuente.PROCESANDO).update(estado=Fuente.PENDIENTE)
        ultima_limpieza = None
        while True:
            if ultima_limpieza is None or time.monotonic() - ultima_limpieza > 3600:
                limpiar_huerfanos()
                ultima_limpieza = time.monotonic()
            while fuente := siguiente():
                services.indexar(fuente)
                self.stdout.write(f"Fuente {fuente.pk}: {fuente.estado}")
            if not continuo:
                return
            time.sleep(ESPERA)
