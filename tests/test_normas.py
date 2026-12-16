"""Lectura del dataset leyes-pe y de las normas verificadas de F75."""

import json

from agente import normas


def _linea(**campos):
    base = {
        "art": "1", "law_id": "DL-295", "rama": "civil", "status": "inForce",
        "spij_url": "https://spij.minjus.gob.pe/x", "titulo": "Código Civil (D.L. Nº 295)",
        "text": "Artículo 1.- Texto ficticio.",
    }  # fmt: skip
    return json.dumps(base | campos)


def test_limpiar_epigrafe():
    assert normas.limpiar_epigrafe(
        "Artículo 1.- La defensa de la persona.\nDerechos fundamentales de la persona"
    ) == ("Artículo 1.- La defensa de la persona.")
    inciso = "Artículo 2.- Toda persona tiene derecho:\n1. A la vida"
    assert normas.limpiar_epigrafe(inciso) == inciso
    con_punto = "Artículo 3.- Primero.\nSegundo párrafo."
    assert normas.limpiar_epigrafe(con_punto) == con_punto
    assert (
        normas.limpiar_epigrafe("Una sola línea sin punto")
        == "Una sola línea sin punto"
    )


def test_leer_jsonl_excluye_ordenanzas_regionales_y_marca_derogados():
    lineas = [
        _linea(art="315", text="Artículo 315.- Texto ficticio.\nCargas de la sociedad"),
        _linea(art="2", status="repealed"),
        _linea(law_id="OR-CUSCO-H1", rama="descentralizacion"),
        _linea(
            law_id="LEY-27972",
            rama="descentralizacion",
            titulo="Ley Orgánica de Municipalidades (Ley Nº 27972)",
        ),
    ]
    filas = normas.leer_jsonl(lineas)
    assert [(f["norma_id"], f["art"], f["vigente"]) for f in filas] == [
        ("DL-295", "315", True), ("DL-295", "2", False), ("LEY-27972", "1", True),
    ]  # fmt: skip
    assert filas[0]["texto"] == "Artículo 315.- Texto ficticio."
    assert filas[0]["url"] == "https://spij.minjus.gob.pe/x"


def test_leer_normas_md():
    md = (
        "# Normas\n\nIntro.\n\n## Código Civil · Hipoteca\n\n"
        "- **Art. 1097.** *(modificado)* Texto ficticio de hipoteca.\n\n"
        "## Ley 28194 (bancarización), según el D. Leg. 1529 (2022)\n\n"
        "- **Art. 5-A.** Texto ficticio de medios de pago.\n"
    )
    assert [(f["norma_id"], f["art"]) for f in normas.leer_normas_md(md)] == [
        ("DL-295", "1097"),
        ("LEY-28194", "5-A"),
    ]
    assert (
        normas.leer_normas_md(md)[1]["titulo"]
        == "Ley 28194 (bancarización), según el D. Leg. 1529 (2022)"
    )


def test_alias():
    assert {"codigo civil", "d l 295", "decreto legislativo 295"} <= set(
        normas.alias("DL-295", "Código Civil (D.L. Nº 295)")
    )
    assert "ley 28194" in normas.alias("LEY-28194", "Ley 28194 (bancarización)")


def test_diferencias():
    viejos = {
        ("A", "1"): ("h1", True),
        ("A", "2"): ("h2", True),
        ("A", "3"): ("h3", True),
    }
    nuevos = {
        ("A", "1"): ("h1", True),
        ("A", "2"): ("h2b", True),
        ("A", "3"): ("h3", False),
        ("A", "4"): ("h4", True),
    }
    assert normas.diferencias(viejos, nuevos) == {
        "nuevos": 1,
        "modificados": 1,
        "derogados": 1,
    }
