"""FR-012/FR-013: las citas las valida el código, no el modelo."""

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


def test_sin_citas_con_fragmentos_es_sin_respaldo():
    assert citas.validar("Respuesta sin marcas.", FRAG)[2] is True
    assert citas.validar("Respuesta sin marcas.", [])[2] is False
