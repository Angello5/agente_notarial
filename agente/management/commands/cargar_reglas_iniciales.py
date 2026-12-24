"""FR-033: cada ítem numerado de `agente/actos/*.md` (checklists de F75) se vuelve una
regla del criterio Institucional. Idempotente: no repite una regla activa igual."""

import re
from pathlib import Path

from django.core.management.base import BaseCommand

from agente.models import Regla

ACTOS = Path(__file__).resolve().parents[2] / "actos"
ITEM = re.compile(r"^\d+\.[ \t]++(.+)$", re.M)
# [NEEDS CLARIFICATION] la severidad de cada ítem la debe fijar la notaría; mientras
# tanto todas entran como «media» y se editan en la pantalla de reglas.
SEVERIDAD_INICIAL = Regla.MEDIA


class Command(BaseCommand):
    help = "Carga los checklists de F75 como reglas institucionales."

    def add_arguments(self, parser):
        parser.add_argument("--carpeta", default=str(ACTOS))

    def handle(self, carpeta, **_):
        nuevas = 0
        for archivo in sorted(Path(carpeta).glob("*.md")):
            acto = archivo.stem
            for item in ITEM.findall(archivo.read_text(encoding="utf-8")):
                descripcion = item.replace("**", "").strip()
                titulo = f"{acto.capitalize()} · {descripcion.split(':')[0][:120]}"
                _, creada = Regla.objects.get_or_create(
                    area=None,
                    dueno=None,
                    activa=True,
                    titulo=titulo,
                    descripcion=descripcion,
                    defaults={
                        "severidad": SEVERIDAD_INICIAL,
                        "tipos_documento": [acto],
                    },
                )
                nuevas += creada
        self.stdout.write(f"Reglas institucionales nuevas: {nuevas}")
