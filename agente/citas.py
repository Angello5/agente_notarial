"""FR-012/FR-013: el modelo cita con [F#]; el código conserva solo los marcadores de
fragmentos que de verdad se enviaron. No depende de que el modelo obedezca."""

import re

_MARCA = re.compile(r"\[F(\d+)\]")


def validar(texto, fragmentos):
    """Devuelve (texto sin marcas inventadas ni repetidas, citas usadas, sin_respaldo)."""
    usados = set()

    def revisar(m):
        n = int(m.group(1))
        if not 1 <= n <= len(fragmentos):
            return ""
        usados.add(n)
        return m.group(0)

    limpio = _MARCA.sub(revisar, texto)
    limpio = re.sub(r"(\[F\d+\])(?:\s*\1)+", r"\1", limpio)  # [F1][F1] → [F1]
    limpio = re.sub(
        r"[ \t]+([.,;:])", r"\1", limpio
    )  # espacio que dejó una marca borrada
    citas = [{"n": n, **fragmentos[n - 1]} for n in sorted(usados)]
    return limpio, citas, bool(fragmentos) and not citas
