"""Lectura pura (sin Django) del dataset leyes-pe y de las normas verificadas de F75."""

import json
import re

from .busqueda import normalizar

VERIFICADAS_MD = {"Código Civil": "DL-295"}  # sección de normas_peru.md → norma_id
ALIAS_EXTRA = {"CON-1993": ("constitucion",)}  # cómo se la nombra en la práctica
_INCISO = re.compile(r"^\s*(\d+|[a-zA-Z]|[ivxlcIVXLC]+)\s*[.)\-]")
_FIN = '.:;)”"»'
_EPIGRAFE_MAX = 90
_ART_MD = re.compile(r"^- \*\*Art\. ([\w-]+)\.\*\*\s*(?:\*\([^)]*\)+\*\s*)?(.+)$")
_TITULO_CORTO = re.compile(r"^(.*?)\s*\(")
_NUMERO = re.compile(r"^(DL|LEY)-(\d+)$")


def limpiar_epigrafe(texto):
    """Quita la última línea si es el epígrafe del artículo siguiente que leyes-pe deja
    pegado: corta, sin puntuación final y que no es un inciso."""
    lineas = texto.rstrip().split("\n")
    ultima = lineas[-1].strip()
    if (
        len(lineas) > 1
        and len(ultima) <= _EPIGRAFE_MAX
        and ultima[-1:] not in _FIN
        and not _INCISO.match(ultima)
    ):
        lineas = lineas[:-1]
    return "\n".join(lineas).rstrip()


def leer_jsonl(lineas):
    """Artículos nacionales de leyes-pe; excluye las ordenanzas regionales (OR-)."""
    filas = []
    for linea in lineas:
        if not linea.strip():
            continue
        r = json.loads(linea)
        if r["law_id"].startswith("OR-"):
            continue
        filas.append(
            {
                "norma_id": r["law_id"],
                "titulo": r["titulo"],
                "art": r["art"],
                "texto": limpiar_epigrafe(r["text"]),
                "vigente": r["status"] == "inForce",
                "url": r["spij_url"],
            }
        )
    return filas


def leer_normas_md(texto):
    """Artículos de `agente/prompt/normas_peru.md` (verificados a mano en F75)."""
    filas, norma, titulo = [], None, ""
    for linea in texto.splitlines():
        if linea.startswith("## "):
            titulo = linea[3:].strip()
            nombre = titulo.split(" · ")[0]
            ley = re.match(r"Ley (\d+)", nombre)
            norma = VERIFICADAS_MD.get(nombre) or (
                f"LEY-{ley.group(1)}" if ley else None
            )
        elif norma and (m := _ART_MD.match(linea)):
            filas.append(
                {
                    "norma_id": norma,
                    "titulo": titulo,
                    "art": m.group(1),
                    "texto": m.group(2).strip(),
                    "vigente": True,
                    "url": "",
                }
            )
    return filas


def alias(norma_id, titulo):
    """Nombres con que se cita la norma, ya normalizados («codigo civil», «d l 295»)."""
    nombres = set(ALIAS_EXTRA.get(norma_id, ()))
    if m := _TITULO_CORTO.match(titulo):
        nombres.add(normalizar(m.group(1)))
    if m := re.search(r"\(([^)]*)\)", titulo):
        nombres.add(normalizar(m.group(1)))
    if m := _NUMERO.match(norma_id):
        tipo, numero = m.groups()
        if tipo == "DL":
            nombres |= {
                f"d l {numero}",
                f"decreto legislativo {numero}",
                f"d leg {numero}",
                f"dl {numero}",
            }
        else:
            nombres.add(f"ley {numero}")
    return sorted(n for n in nombres if n)


def diferencias(viejos, nuevos):
    """viejos/nuevos: {(norma, art): (hash, vigente)} → cuántos nuevos, modificados y derogados."""
    nuevos_n = sum(k not in viejos for k in nuevos)
    modificados = sum(k in viejos and viejos[k][0] != h for k, (h, _) in nuevos.items())
    derogados = sum(
        v and not nuevos.get(k, (None, False))[1] for k, (_, v) in viejos.items()
    )
    return {"nuevos": nuevos_n, "modificados": modificados, "derogados": derogados}
