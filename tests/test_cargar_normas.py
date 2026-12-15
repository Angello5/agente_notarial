"""FR-009/FR-010: carga verificada, idempotente y con informe de diferencias."""

import hashlib
import json

import pytest
from django.core.management import CommandError, call_command

from agente.models import Fragmento, Fuente

pytestmark = pytest.mark.django_db


def _jsonl(
    tmp_path,
    texto_315="Artículo 315.- Texto ficticio de bienes sociales.\nCargas de la sociedad",
):
    filas = [
        {"art": "315", "text": texto_315, "status": "inForce"},
        {
            "art": "316",
            "text": "Artículo 316.- Texto ficticio derogado.",
            "status": "repealed",
        },
        {
            "art": "1",
            "text": "Artículo 1.- Texto ficticio regional.",
            "status": "inForce",
            "law_id": "OR-CUSCO-H1",
        },
    ]
    ruta = tmp_path / "leyes.jsonl"
    ruta.write_text(
        "\n".join(
            json.dumps(
                {
                    "law_id": "DL-295",
                    "rama": "civil",
                    "titulo": "Código Civil (D.L. Nº 295)",
                    "spij_url": "https://spij.minjus.gob.pe/f",
                }
                | f
            )
            for f in filas
        ),
        encoding="utf-8",
    )
    return ruta, hashlib.sha256(ruta.read_bytes()).hexdigest()


@pytest.fixture
def md(tmp_path):
    ruta = tmp_path / "normas.md"
    ruta.write_text(
        "## Código Civil · Sociedad\n\n- **Art. 315.** Texto verificado ficticio.\n\n"
        "## Ley 28194 (bancarización)\n\n- **Art. 5-A.** Texto ficticio de medios de pago.\n",
        encoding="utf-8",
    )
    return ruta


def _cargar(ruta, sha, md, capsys):
    call_command(
        "cargar_normas",
        str(ruta),
        "--sha256",
        sha,
        "--md",
        str(md),
        "--etiqueta",
        "leyes-pe ficticio",
    )
    return capsys.readouterr().out


def test_hash_distinto_no_carga_nada(tmp_path, md, e5_doble):
    ruta, _ = _jsonl(tmp_path)
    with pytest.raises(CommandError):
        call_command("cargar_normas", str(ruta), "--sha256", "0" * 64, "--md", str(md))
    assert not Fuente.objects.exists()


def test_carga_idempotente_con_verificadas_y_diferencias(
    tmp_path, md, e5_doble, capsys
):
    ruta, sha = _jsonl(tmp_path)
    salida = _cargar(ruta, sha, md, capsys)
    assert "nuevos 3" in salida
    cc = Fuente.objects.get(norma_id="DL-295")
    assert (
        cc.area is None
        and cc.dueno is None
        and cc.estado == Fuente.LISTA
        and cc.tipo == Fuente.NORMA
    )
    art = Fragmento.objects.get(fuente=cc, ubicacion="Art. 315")
    assert art.texto == "Texto verificado ficticio."  # prevalece lo verificado en F75
    assert art.url_oficial == "https://spij.minjus.gob.pe/f"
    assert not Fragmento.objects.get(fuente=cc, ubicacion="Art. 316").vigente
    assert Fragmento.objects.filter(
        fuente__norma_id="LEY-28194", ubicacion="Art. 5-A"
    ).exists()
    assert not Fuente.objects.filter(norma_id__startswith="OR-").exists()

    embebidos = len(e5_doble)
    salida = _cargar(ruta, sha, md, capsys)
    assert "nuevos 0 · modificados 0 · derogados 0" in salida
    assert len(e5_doble) == embebidos  # nada se recalcula si no cambió
    assert Fragmento.objects.count() == 3

    md.write_text(
        "## Ley 28194 (bancarización)\n\n- **Art. 5-A.** Texto ficticio de medios de pago.\n",
        encoding="utf-8",
    )
    ruta, sha = _jsonl(tmp_path, texto_315="Artículo 315.- Texto ficticio modificado.")
    salida = _cargar(ruta, sha, md, capsys)
    assert "modificados 1" in salida
    assert (
        Fragmento.objects.get(ubicacion="Art. 315").texto
        == "Artículo 315.- Texto ficticio modificado."
    )
