"""Núcleo puro de la búsqueda (sin Django): referencias directas a artículos,
ranking por coseno y partición de documentos en fragmentos citables."""

import re
import unicodedata

import numpy as np

LARGO_FRAGMENTO = 1500  # caracteres; e5 lee ~512 tokens
_ARTICULO = re.compile(r"\b(?:art|arts|articulo|articulos)\s+(\d+(?:-[a-z])?)\b")
_ENCABEZADO = re.compile(
    r"^\s*art[íi]culo\s+(\d+(?:\s*-\s*[a-z])?)\b", re.IGNORECASE | re.MULTILINE
)
_SOBRAN = {"n", "no", "nº", "n°", "nro"}
_VENTANA = 60  # la norma se nombra justo después del número


def normalizar(texto):
    """Minúsculas, sin tildes ni puntuación; conserva «5-A» y quita «Nº»."""
    sin_tildes = "".join(
        c
        for c in unicodedata.normalize("NFKD", texto.lower())
        if not unicodedata.combining(c)
    )
    sin_tildes = re.sub(r"(\d)\s*-\s*([a-z])\b", r"\1-\2", sin_tildes)
    palabras = re.sub(r"[^\w-]+|(?<!\d)-|-(?![a-z])", " ", sin_tildes).split()
    return " ".join(p for p in palabras if p not in _SOBRAN)


def referencias(texto, alias):
    """[(norma_id, artículo)] citados como «art. N del <alias>». `alias` va normalizado."""
    plano = normalizar(texto)
    encontradas = []
    for m in _ARTICULO.finditer(plano):
        despues = plano[m.end() : m.end() + _VENTANA]
        norma = next(
            (
                n
                for a, n in sorted(alias.items(), key=lambda x: -len(x[0]))
                if f" {a}" in f" {despues}"
            ),
            None,
        )
        par = (norma, m.group(1).upper())
        if norma and par not in encontradas:
            encontradas.append(par)
    return encontradas


def ordenar(vector, matriz, k):
    """Índices de las k filas más parecidas (los vectores e5 ya vienen normalizados)."""
    puntajes = matriz @ vector
    return [int(i) for i in np.argsort(-puntajes, kind="stable")[:k]]


def _trozos(texto):
    """Corta en párrafos hasta LARGO_FRAGMENTO; un párrafo más largo se corta en seco."""
    actual = ""
    for parrafo in texto.split("\n"):
        while len(parrafo) > LARGO_FRAGMENTO:
            if actual:
                yield actual
                actual = ""
            yield parrafo[:LARGO_FRAGMENTO]
            parrafo = parrafo[LARGO_FRAGMENTO:]
        if actual and len(actual) + 1 + len(parrafo) > LARGO_FRAGMENTO:
            yield actual
            actual = parrafo
        else:
            actual = f"{actual}\n{parrafo}" if actual else parrafo
    if actual.strip():
        yield actual


def partir(texto):
    """[(ubicación, texto)]: por artículo si la página los tiene; si no, por página."""
    salida = []
    for n, pagina in enumerate(texto.split("\f"), start=1):
        cortes = list(_ENCABEZADO.finditer(pagina))
        if cortes:
            if pagina[: cortes[0].start()].strip():
                salida += [
                    (f"pág. {n}", t.strip())
                    for t in _trozos(pagina[: cortes[0].start()])
                ]
            for m, sig in zip(cortes, [*cortes[1:], None], strict=True):
                cuerpo = pagina[m.start() : sig.start() if sig else None]
                art = re.sub(r"\s", "", m.group(1)).upper()
                salida += [(f"Art. {art}", t.strip()) for t in _trozos(cuerpo)]
        else:
            salida += [(f"pág. {n}", t.strip()) for t in _trozos(pagina)]
    return [(u, t) for u, t in salida if t]
