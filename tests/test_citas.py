"""FR-012/FR-013: las citas las valida el código, no el modelo."""

import re
import time

import pytest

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


# --- FR-042: sin internet, una dirección que no venía en lo recibido es inventada ------
RECIBIDO = "Ver https://www.gob.pe/normas/ficticia y la minuta."


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        # La sección de fuentes se va entera, con las normas que la acompañan.
        (
            "Es de 1 [F1].\n\n**Fuentes:**\n1. https://x.gob.pe/a.pdf (Ley 99, art. 1)\n2. www.y.pe",
            "Es de 1 [F1].",
        ),
        ("Listo.\nFuentes: https://x.gob.pe/a, https://y.gob.pe/b", "Listo."),
        ("Listo.\n\nFuentes:\n- sbs.gob.pe/pep\n", "Listo."),
        # Dentro de una frase se va solo la dirección.
        (
            "Lo publica la SBS (https://x.gob.pe/a). Confírmelo.",
            "Lo publica la SBS. Confírmelo.",
        ),
        ("Vea [la guía](https://x.gob.pe/a) antes.", "Vea la guía antes."),
        ("Vea:\n- https://x.gob.pe/a\n\nFin.", "Vea:\n\nFin."),
        # Lo que sí venía en lo recibido, los marcadores y lo demás no se tocan.
        (
            "Fuentes:\n- https://www.gob.pe/normas/ficticia.",
            "Fuentes:\n- https://www.gob.pe/normas/ficticia.",
        ),
        ("Fuentes: [F1] https://x.gob.pe/a", "Fuentes: [F1]"),
        ("**Fuentes:** **la minuta**", "**Fuentes:** **la minuta**"),
        ("Consulte sunarp.gob.pe o a@x.pe.", "Consulte sunarp.gob.pe o a@x.pe."),
        # Deformadas, que el navegador igual abriría.
        ("Vea https://\\evil.com/x", "Vea"),
        ('Vea https://www.gob.pe"@evil.com/x', "Vea"),
        ("Vea https://(evil.com/x", "Vea"),
        ("Vea [x](https://www.gob.pe/normas/ficticia<@evil.com)", "Vea x"),
        # Parecerse a una recibida no basta: tiene que ser la misma.
        ("Vea https://www.gob.pe/normas", "Vea"),
        ("Vea «www.gob.pe/normas/ficticia».", "Vea «www.gob.pe/normas/ficticia»."),
        ("Asiento D00001.\n\n- S/ 1,200.50", "Asiento D00001.\n\n- S/ 1,200.50"),
    ],
)
def test_quita_las_direcciones_que_el_modelo_no_recibio(texto, esperado):
    assert citas.quitar_enlaces(texto, RECIBIDO) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        # Partida por un marcador inventado o un espacio que `validar` borra después.
        "https:[F99]//evil.com/a",
        "https[F99]://evil.com/a",
        "https ://evil.com/a",
        "https://www.gob.pe ;@evil.com/a",
        # Partida por algo que la propia limpieza borra.
        "https:(www.a.com)//evil.com/a",
        "https: (www.a.com)//evil.com/a",
        "https:[//evil.com/a](www.a.com)",
        # Python corta la dirección en estos caracteres; el navegador, no.
        "https://www.gob.pe\x1f@evil.com/a",
        "https://www.gob.pe\x85@evil.com/a",
    ],
)
def test_ningun_paso_posterior_arma_una_direccion(texto):
    limpio = citas.quitar_enlaces(f"Vea {texto} hoy", "En https://www.gob.pe consta")
    final = citas.validar(limpio, FRAG)[0]
    assert not re.search(r"https?://[^ \t\n)]*evil", final), final


@pytest.mark.parametrize("trozo", ["[", "a.", "a.pe.", "www.", "(", " ", "https://"])
def test_quitar_enlaces_no_se_cuelga(trozo):
    t0 = time.perf_counter()
    citas.quitar_enlaces("https://x.gob.pe/a " + trozo * 40_000, "")
    assert time.perf_counter() - t0 < 1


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


@pytest.mark.parametrize(
    "crudo",
    [
        "no es json [",
        "",
        '{"regla": 7}',
        '[{"regla": 7',
        # Un hallazgo suelto: su `sustento` no es la lista de hallazgos.
        json.dumps(_h(sustento=[])),
        json.dumps(_h(sustento=[1])),
        "Hay un problema en el punto [1].",
        "El arreglo [] no aplica: el pago es en efectivo.",
        "[1]",
        '[{"cita": "se pagará en efectivo"}]',
    ],
)
def test_una_respuesta_ilegible_no_pasa_por_documento_limpio(crudo):
    with pytest.raises(ValueError, match="hallazgos"):
        validar_hallazgos(crudo, DOCUMENTO, {7}, 3)
    assert validar_hallazgos("[]", DOCUMENTO, {7}, 3) == []  # esto sí es limpio


def test_acepta_json_dentro_de_bloque_de_codigo():
    crudo = "```json\n" + json.dumps([_h()]) + "\n```"
    assert len(validar_hallazgos(crudo, DOCUMENTO, {7}, 0)) == 1
