"""Context processor del módulo agente: el ERP que lo aloja lo registra en TEMPLATES."""

import hashlib
from functools import cache
from pathlib import Path

from django.conf import settings

from .services import es_administrador

ESTATICOS = Path(__file__).parent / "static"


@cache
def _version():
    """Huella de agente.css y agente.js: la URL cambia cuando cambia su contenido."""
    huella = hashlib.sha256()
    for archivo in sorted(ESTATICOS.rglob("*")):
        if archivo.is_file():
            huella.update(archivo.read_bytes())
    return huella.hexdigest()[:10]


def menu(request):
    usuario = getattr(request, "user", None)
    activo = bool(
        settings.AGENTE_ACTIVO and usuario is not None and usuario.is_authenticated
    )
    admin = activo and es_administrador(usuario)
    visible = admin or (activo and usuario.groups.filter(name="Usuario").exists())
    return {"agente_menu": visible, "agente_admin": admin, "agente_v": _version()}
