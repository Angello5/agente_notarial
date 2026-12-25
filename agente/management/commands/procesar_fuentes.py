"""Worker (R5): hace los análisis profundos y las fuentes pendientes, uno a uno, y borra
sus temporales. Con --continuo queda escuchando; es el servicio que lanza iniciar.ps1."""

import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from agente import services
from agente.models import Analisis, Fuente

ESPERA = 3  # segundos entre revisiones de la cola
HUERFANOS = 24 * 3600  # temporales que ya nadie usa
COLAS = {"analisis": Analisis, "fuentes": Fuente}  # carpeta temporal → su tabla


def siguiente(modelo):
    with transaction.atomic():
        pendiente = (
            modelo.objects.select_for_update(skip_locked=True)
            .filter(estado=modelo.PENDIENTE)
            .order_by("id")
            .first()
        )
        if pendiente:
            pendiente.estado = modelo.PROCESANDO
            campos = ["estado"]
            if modelo is Analisis:
                pendiente.paso = 1
                campos.append("paso")
            pendiente.save(update_fields=campos)
    return pendiente


def limpiar_huerfanos():
    limite = time.time() - HUERFANOS
    usados = {
        ruta
        for modelo in COLAS.values()
        for ruta in modelo.objects.exclude(ruta_temporal="").values_list(
            "ruta_temporal", flat=True
        )
    }
    for nombre in (*COLAS, "modelo"):  # «modelo»: lo que se envía al proveedor
        carpeta = settings.AGENTE_TEMP_DIR / nombre
        for ruta in carpeta.glob("*") if carpeta.is_dir() else ():
            if str(ruta) not in usados and ruta.stat().st_mtime < limite:
                ruta.unlink(missing_ok=True)


class Command(BaseCommand):
    help = "Atiende análisis profundos y fuentes pendientes (con --continuo, sin terminar)."

    def add_arguments(self, parser):
        parser.add_argument("--continuo", action="store_true")

    def handle(self, continuo, **_):
        # Si el worker se cortó a mitad, lo suyo vuelve a la cola (su archivo sigue ahí).
        for modelo in COLAS.values():
            modelo.objects.filter(estado=modelo.PROCESANDO).update(
                estado=modelo.PENDIENTE
            )
        ultima_limpieza = None
        while True:
            if ultima_limpieza is None or time.monotonic() - ultima_limpieza > 3600:
                limpiar_huerfanos()
                ultima_limpieza = time.monotonic()
            # ponytail: un solo proceso; un escaneo largo retrasa un análisis. Si molesta,
            # separar las colas en dos comandos, cada uno con su propio reinicio.
            while True:
                if analisis := siguiente(Analisis):
                    services.ejecutar_analisis(analisis)
                    self.stdout.write(f"Análisis {analisis.pk}: terminado")
                elif fuente := siguiente(Fuente):
                    services.indexar(fuente)
                    self.stdout.write(f"Fuente {fuente.pk}: {fuente.estado}")
                else:
                    break
            if not continuo:
                return
            time.sleep(ESPERA)
