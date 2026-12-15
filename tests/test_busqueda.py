"""Núcleo puro de la búsqueda: referencias directas, ranking y partición."""

import numpy as np

from agente import busqueda

ALIAS = {"codigo civil": "DL-295", "ley 28194": "LEY-28194", "d l 295": "DL-295"}


def test_referencias_directas_a_articulos():
    assert busqueda.referencias("¿Qué dice el art. 315 del Código Civil?", ALIAS) == [
        ("DL-295", "315")
    ]
    assert busqueda.referencias("artículo 5-A de la Ley 28194", ALIAS) == [
        ("LEY-28194", "5-A")
    ]
    assert busqueda.referencias("Artículo 949 del D.L. Nº 295", ALIAS) == [
        ("DL-295", "949")
    ]
    assert busqueda.referencias("¿quién firma una venta de bien social?", ALIAS) == []
    assert busqueda.referencias("art. 315 de la ley de mi barrio", ALIAS) == []


def test_ordenar_por_coseno_descendente():
    matriz = np.array([[1, 0], [0.6, 0.8], [0, 1]], dtype=np.float32)
    assert busqueda.ordenar(np.array([0, 1], dtype=np.float32), matriz, 2) == [2, 1]
    assert busqueda.ordenar(np.array([1, 0], dtype=np.float32), matriz, 10) == [0, 1, 2]


def test_partir_por_articulo_pagina_y_largo():
    texto = "Artículo 1.- Uno.\nArtículo 2.- Dos.\fSolo texto de la página dos."
    assert busqueda.partir(texto) == [
        ("Art. 1", "Artículo 1.- Uno."),
        ("Art. 2", "Artículo 2.- Dos."),
        ("pág. 2", "Solo texto de la página dos."),
    ]
    largo = "\n".join(["Párrafo ficticio de prueba."] * 200)
    trozos = busqueda.partir(largo)
    assert len(trozos) > 1 and all(
        len(t) <= busqueda.LARGO_FRAGMENTO for _, t in trozos
    )
    assert {u for u, _ in trozos} == {"pág. 1"}
    assert busqueda.partir(" \f \n") == []
