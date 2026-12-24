"""Ajustes del módulo agente, leídos del entorno.

Los importa el proyecto que lo aloja (`from agente.ajustes import *`): el propio
repo agente_notarial o el confrontador, que es el ERP principal.
"""

import json
import os
import tempfile
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured


def _positive_setting(name, default):
    value = os.environ.get(name, str(default))
    try:
        value = int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise ImproperlyConfigured(f"{name} must be a positive integer")
    return value


_temporal = Path(
    os.environ.get("AGENTE_TEMP_DIR", Path(tempfile.gettempdir()) / "agente-notarial")
).expanduser()
if not _temporal.is_absolute():
    raise ImproperlyConfigured("AGENTE_TEMP_DIR must be an absolute path")
# Subidas al banco: temporales hasta que el worker las lee (constitución IV).
AGENTE_TEMP_DIR = _temporal.resolve()
if AGENTE_TEMP_DIR.is_relative_to((Path(__file__).parent / "static").resolve()):
    raise ImproperlyConfigured("AGENTE_TEMP_DIR cannot be served as static")
MAX_ARCHIVO = _positive_setting("MAX_ARCHIVO", 25 * 1024 * 1024)
# e5 (búsqueda semántica): modelos fuera del repo, verificados por SHA-256.
MODELOS_DIR = (
    Path(os.environ.get("MODELOS_DIR", Path.home() / "notaria-modelos" / "sentido"))
    .expanduser()
    .resolve()
)
MODELOS_HILOS = _positive_setting("MODELOS_HILOS", 3)
# Interruptor del agente (constitución I): apagado, la ruta no existe y el menú
# no lo muestra. Sin claves en el repositorio: CLI del servidor o rol de AWS.
AGENTE_ACTIVO = os.environ.get("AGENTE_ACTIVO", "").lower() in {"1", "true", "yes"}
AGENTE_PROVEEDOR = os.environ.get(
    "AGENTE_PROVEEDOR", "claude"
)  # claude | codex | bedrock
# bedrock: id de modelo para la API Converse (p. ej. zai.glm-5); credenciales del rol de la instancia.
AGENTE_BEDROCK_MODELO = os.environ.get("AGENTE_BEDROCK_MODELO", "").strip()
# Análisis profundo (FR-038): modelo propio; vacío = el mismo de las preguntas.
AGENTE_BEDROCK_MODELO_PROFUNDO = os.environ.get(
    "AGENTE_BEDROCK_MODELO_PROFUNDO", ""
).strip()
# Campos propios de ese modelo (`additionalModelRequestFields` de Converse), en JSON.
try:
    AGENTE_BEDROCK_EXTRA_PROFUNDO = json.loads(
        os.environ.get("AGENTE_BEDROCK_EXTRA_PROFUNDO") or "{}"
    )
except ValueError as exc:
    raise ImproperlyConfigured(
        "AGENTE_BEDROCK_EXTRA_PROFUNDO must be a JSON object"
    ) from exc
if not isinstance(AGENTE_BEDROCK_EXTRA_PROFUNDO, dict):
    raise ImproperlyConfigured("AGENTE_BEDROCK_EXTRA_PROFUNDO must be a JSON object")
AGENTE_CODEX_PERMITIDO = os.environ.get("AGENTE_CODEX_PERMITIDO", "").lower() in {
    "1",
    "true",
    "yes",
}
AGENTE_CODEX_MODELO = os.environ.get("AGENTE_CODEX_MODELO", "")  # vacío = el de la CLI
AGENTE_MAX_ADJUNTO = _positive_setting("AGENTE_MAX_ADJUNTO", 10 * 1024 * 1024)
AGENTE_MAX_CONTEXTO = _positive_setting("AGENTE_MAX_CONTEXTO", 120_000)  # caracteres
AGENTE_TIMEOUT = _positive_setting("AGENTE_TIMEOUT", 120)
AGENTE_TIMEOUT_PROFUNDO = _positive_setting("AGENTE_TIMEOUT_PROFUNDO", 600)  # por paso
AGENTE_SIMULTANEAS = _positive_setting("AGENTE_SIMULTANEAS", 2)

__all__ = [n for n in dir() if n.isupper()]
