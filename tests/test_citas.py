"""FR-012/FR-013: las citas las valida el código, no el modelo."""

import time

from agente import citas

FRAG = [
    {"fragmento_id": 10, "titulo": "Código Civil", "ubicacion": "Art. 315"},
    {"fragmento_id": 11, "titulo": "Código Civil", "ubicacion": "Art. 310"},
]


def test_cita_valida_se_conserva_e_inexistente_se_elimina():
    texto, lista, sin_respaldo = citas.validar(
        "Intervienen ambos [F1]. Otra cosa [F9].", FRAG
    )
    assert texto == "Intervienen ambos [F1]. Otra cosa."
    assert lista == [
        {"n": 1, "fragmento_id": 10, "titulo": "Código Civil", "ubicacion": "Art. 315"}
    ]
    assert not sin_respaldo


def test_repetidas_se_deduplican():
    texto, lista, _ = citas.validar("Ambos [F2][F2] y [F1] [F1].", FRAG)
    assert texto == "Ambos [F2] y [F1]."
    assert [c["n"] for c in lista] == [1, 2]


def test_muchos_espacios_seguidos_no_cuelgan_la_validacion():
    t0 = time.perf_counter()
    citas.validar("Texto" + " " * 40_000 + "fin", FRAG)
    assert time.perf_counter() - t0 < 1


def test_sin_citas_con_fragmentos_es_sin_respaldo():
    assert citas.validar("Respuesta sin marcas.", FRAG)[2] is True
    assert citas.validar("Respuesta sin marcas.", [])[2] is False


# --- T031: hallazgos de una revisión (FR-031) ---------------------------------------
import json  # noqa: E402

from agente.citas import validar_hallazgos  # noqa: E402

DOCUMENTO = "CLÁUSULA TERCERA: El precio es de S/ 250,000 que se pagará en efectivo."


def _h(**k):
    return {"regla": 7, "cita": "se pagará en efectivo", "explicacion": "x", **k}


def test_hallazgo_valido_con_cita_literal_sin_importar_espacios_ni_mayusculas():
    crudo = json.dumps([_h(cita="SE  PAGARÁ\nen efectivo", sustento=["F2", 1, 9])])
    [h] = validar_hallazgos(crudo, DOCUMENTO, {7}, 3)
    assert h["regla"] == 7
    assert h["sustento"] == [1, 2]


def test_descarta_cita_inexistente_y_regla_no_enviada():
    crudo = json.dumps([_h(cita="pago con cheque de gerencia"), _h(regla=99)])
    assert validar_hallazgos(crudo, DOCUMENTO, {7}, 3) == []


def test_json_mal_formado_da_lista_vacia(caplog):
    assert validar_hallazgos("no es json [", DOCUMENTO, {7}, 3) == []
    assert "hallazgos" in caplog.text


def test_acepta_json_dentro_de_bloque_de_codigo():
    crudo = "```json\n" + json.dumps([_h()]) + "\n```"
    assert len(validar_hallazgos(crudo, DOCUMENTO, {7}, 0)) == 1
