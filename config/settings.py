"""Django settings del agente notarial (módulo del ERP Notarial)."""

import os
import tempfile
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set.")
DEBUG = os.environ.get("DJANGO_DEBUG", "").lower() in {"1", "true", "yes"}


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
if AGENTE_TEMP_DIR.is_relative_to((BASE_DIR / "static").resolve()):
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
AGENTE_CODEX_PERMITIDO = os.environ.get("AGENTE_CODEX_PERMITIDO", "").lower() in {
    "1",
    "true",
    "yes",
}
AGENTE_CODEX_MODELO = os.environ.get("AGENTE_CODEX_MODELO", "")  # vacío = el de la CLI
AGENTE_MAX_ADJUNTO = _positive_setting("AGENTE_MAX_ADJUNTO", 10 * 1024 * 1024)
AGENTE_MAX_CONTEXTO = _positive_setting("AGENTE_MAX_CONTEXTO", 120_000)  # caracteres
AGENTE_TIMEOUT = _positive_setting("AGENTE_TIMEOUT", 120)
AGENTE_SIMULTANEAS = _positive_setting("AGENTE_SIMULTANEAS", 2)
ALLOWED_HOSTS = [
    host
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host
]

INSTALLED_APPS = [
    "config.apps.ERPAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "crispy_forms",
    "crispy_bootstrap5",
    "accounts.apps.AccountsConfig",
    "core",
    "agente.apps.AgenteConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.ForcePasswordChangeMiddleware",
]

ROOT_URLCONF = "config.urls"
# Nombre e imagen de la notaría; los reales se configuran en el servidor.
ERP_NOMBRE = os.environ.get("ERP_NOMBRE", "ERP Notarial")
ERP_LOGO = os.environ.get("ERP_LOGO", "").strip()
# Ícono de la pestaña del navegador (URL de una imagen), igual de configurable.
ERP_ICONO = os.environ.get("ERP_ICONO", "").strip()
ERP_DIRECCION = os.environ.get("ERP_DIRECCION", "").strip()
# Enlace del menú al módulo Confrontador (otro repositorio); vacío = no se muestra.
ERP_CONFRONTADOR_URL = os.environ.get("ERP_CONFRONTADOR_URL", "").strip()
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.marca",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

_clave_db = os.environ.get("DB_PASSWORD")
if not _clave_db:
    raise ImproperlyConfigured("DB_PASSWORD must be set.")
# PostgreSQL 17. La base se crea con scripts/postgresql/crear_base.sql, con una
# colación determinista: distingue mayúsculas y tildes.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "agente_notarial"),
        "USER": os.environ.get("DB_USER", "agente_notarial"),
        "PASSWORD": _clave_db,
        "HOST": os.environ.get("DB_HOST", "localhost"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "OPTIONS": {"sslmode": os.environ.get("DB_SSLMODE", "prefer")},
    }
}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# IIS sirve /static/ desde aquí en producción.
STATIC_ROOT = Path(os.environ.get("STATIC_ROOT", BASE_DIR / "staticfiles"))
# Registros rotados en el servidor; sin la variable, consola.
_registros = os.environ.get("ERP_REGISTROS_DIR", "").strip()
if _registros:
    Path(_registros).mkdir(parents=True, exist_ok=True)
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "simple": {
                "format": "{asctime} {levelname} {name}: {message}",
                "style": "{",
            }
        },
        "handlers": {
            "archivo": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(Path(_registros) / "erp.log"),
                "maxBytes": 5 * 1024 * 1024,
                "backupCount": 10,
                "encoding": "utf-8",
                "formatter": "simple",
            }
        },
        "root": {"handlers": ["archivo"], "level": "WARNING"},
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CRISPY_ALLOWED_TEMPLATE_PACKS = ["bootstrap5"]
CRISPY_TEMPLATE_PACK = "bootstrap5"
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
# Nombres propios: las cookies se separan por host, no por puerto, y el
# confrontador puede correr en el mismo equipo.
SESSION_COOKIE_NAME = "agente_sesion"
CSRF_COOKIE_NAME = "agente_csrftoken"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "login"
