"""Django settings for tests only."""

import os
import tempfile

os.environ["DJANGO_SECRET_KEY"] = "test-only-" + "not-for-deployment"
# Los tests prueban el nombre por defecto, nunca el del servidor.
os.environ.pop("ERP_NOMBRE", None)
os.environ["AGENTE_TEMP_DIR"] = tempfile.mkdtemp(prefix="temporales-prueba-")
# Sin modelos reales: los tests usan un doble de e5 y nunca cargan ONNX.
os.environ["MODELOS_DIR"] = tempfile.mkdtemp(prefix="modelos-prueba-")

from config.settings import *  # noqa: F403
