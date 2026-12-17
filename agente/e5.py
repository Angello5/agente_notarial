"""Embeddings con multilingual-e5-small en ONNX Runtime, en CPU y sin red.

Recortado de la capa de sentido del confrontador (F61): mismo modelo y mismas
huellas. Cada archivo se verifica contra su SHA-256 antes de cargarlo.
"""

import hashlib
import tomllib
from pathlib import Path

MANIFIESTO = Path(__file__).with_name("e5.toml")
LARGO_MAXIMO = 512
LOTE = 8
DIMENSION = 384
PREFIJOS = ("query", "passage")  # pregunta o fragmento guardado


class ModelosNoDisponibles(RuntimeError):
    """Falta el modelo o no coincide con su huella."""


def leer_manifiesto(ruta=MANIFIESTO):
    return tomllib.loads(Path(ruta).read_text(encoding="utf-8"))


def _sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def verificar(carpeta, manifiesto=None):
    """Archivos que faltan o cuya huella no coincide con el manifiesto."""
    datos = leer_manifiesto() if manifiesto is None else manifiesto
    problemas = []
    for campo in ("onnx", "vocabulario"):
        nombre = datos[campo]
        ruta = Path(carpeta) / nombre
        if not ruta.is_file():
            problemas.append(f"{nombre}: no está")
        elif _sha256(ruta) != datos[f"sha256_{campo}"]:
            problemas.append(f"{nombre}: huella distinta")
    return problemas


def a_bytes(vector):
    import numpy as np

    return np.asarray(vector, dtype=np.float32).tobytes()


def desde_bytes(crudo):
    import numpy as np

    return np.frombuffer(crudo, dtype=np.float32)


class E5:
    """El modelo cargado una vez por proceso (el worker lo reutiliza)."""

    def __init__(self, sesion, tokenizador):
        self.sesion = sesion
        self.tok = tokenizador

    @classmethod
    def cargar(cls, carpeta, hilos=3):
        datos = leer_manifiesto()
        problemas = verificar(carpeta, datos)
        if problemas:
            raise ModelosNoDisponibles("; ".join(problemas))
        import onnxruntime as ort
        from tokenizers import Tokenizer

        opciones = ort.SessionOptions()
        opciones.intra_op_num_threads = hilos
        opciones.inter_op_num_threads = 1
        opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        sesion = ort.InferenceSession(
            str(Path(carpeta) / datos["onnx"]),
            opciones,
            providers=["CPUExecutionProvider"],
        )
        tok = Tokenizer.from_file(str(Path(carpeta) / datos["vocabulario"]))
        tok.enable_truncation(max_length=LARGO_MAXIMO)
        tok.enable_padding(
            pad_id=tok.token_to_id(datos["relleno"]), pad_token=datos["relleno"]
        )
        return cls(sesion, tok)

    def embeber(self, textos, prefijo):
        """Vectores float32 de norma 1, uno por texto."""
        import numpy as np

        if prefijo not in PREFIJOS:
            raise ValueError(f"prefijo desconocido: {prefijo}")
        salida = []
        for i in range(0, len(textos), LOTE):
            cod = self.tok.encode_batch(
                [f"{prefijo}: {t}" for t in textos[i : i + LOTE]]
            )
            entradas = {
                "input_ids": np.array([c.ids for c in cod], dtype=np.int64),
                "attention_mask": np.array(
                    [c.attention_mask for c in cod], dtype=np.int64
                ),
            }
            oculto = self.sesion.run(None, entradas)[0]
            mascara = entradas["attention_mask"][..., None]
            media = (oculto * mascara).sum(1) / mascara.sum(1)
            salida.append(media / np.linalg.norm(media, axis=1, keepdims=True))
        return np.concatenate(salida).astype(np.float32)
