"""T037: los checklists de F75 se cargan como reglas institucionales (FR-033)."""

import pytest
from django.core.management import call_command

from agente.models import Regla

pytestmark = pytest.mark.django_db


def test_cada_item_numerado_es_una_regla_y_es_idempotente(tmp_path):
    (tmp_path / "permuta.md").write_text(
        "BORRADOR.\n\n1. Partida ficticia: titular y cargas.\n2. Identidad de **cada** parte.\n",
        encoding="utf-8",
    )
    call_command("cargar_reglas_iniciales", "--carpeta", str(tmp_path))
    call_command("cargar_reglas_iniciales", "--carpeta", str(tmp_path))
    reglas = list(Regla.objects.order_by("id"))
    assert [r.titulo for r in reglas] == [
        "Permuta · Partida ficticia",
        "Permuta · Identidad de cada parte.",
    ]
    assert all(r.area is None and r.dueno is None for r in reglas)
    assert reglas[0].descripcion == "Partida ficticia: titular y cargas."
    assert reglas[0].tipos_documento == ["permuta"]
