"""T030b: un archivo subido no puede agotar memoria ni CPU del servidor."""

import zipfile

import pymupdf
import pytest

from adaptadores import extraccion


@pytest.mark.parametrize("ext", [".docx", ".xlsx", ".odt"])
def test_zip_inflado_se_rechaza_antes_de_leerlo(tmp_path, ext):
    ruta = tmp_path / f"inflado{ext}"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("contenido.xml", "<w:t>" + "0" * 2_000_000 + "</w:t>")
    with pytest.raises(ValueError, match="comprimido"):
        extraccion.leer_con_calidad(ruta, cache=False)


def test_docx_normal_se_lee(tmp_path):
    ruta = tmp_path / "normal.docx"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "word/document.xml",
            "<w:p><w:r><w:t>Texto ficticio de prueba.</w:t></w:r></w:p>",
        )
    assert "Texto ficticio" in extraccion.leer_con_calidad(ruta, cache=False)["texto"]


def test_pdf_con_demasiadas_paginas_se_rechaza(tmp_path, monkeypatch):
    monkeypatch.setattr(extraccion, "MAX_PAGINAS", 2)
    ruta = tmp_path / "largo.pdf"
    doc = pymupdf.open()
    for _ in range(3):
        doc.new_page().insert_text((72, 72), "Texto ficticio")
    doc.save(ruta)
    with pytest.raises(ValueError, match="páginas"):
        extraccion.leer_con_calidad(ruta, cache=False)


def test_pagina_gigante_se_rasteriza_a_menor_resolucion():
    assert extraccion._dpi_seguro(595, 842) == extraccion.DPI  # A4
    enorme = extraccion._dpi_seguro(14_400, 14_400)  # 200 × 200 pulgadas
    assert enorme < extraccion.DPI
    assert (14_400 / 72 * enorme) ** 2 <= extraccion.MAX_PIXELES * 1.01
