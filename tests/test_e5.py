import hashlib

import numpy as np
import pytest

from agente import e5


class _Codificado:
    def __init__(self, n):
        self.ids = [1] * n
        self.attention_mask = [1] * n


class _Tokenizador:
    def __init__(self):
        self.vistos = []

    def encode_batch(self, textos):
        self.vistos += textos
        return [_Codificado(3) for _ in textos]


class _Sesion:
    def run(self, _salidas, entradas):
        lote, largo = entradas["input_ids"].shape
        return [np.full((lote, largo, 4), 2.0, dtype=np.float32)]


def test_embeber_aplica_prefijo_y_normaliza():
    tok = _Tokenizador()
    modelo = e5.E5(_Sesion(), tok)
    vectores = modelo.embeber(["uno", "dos"], "passage")
    assert tok.vistos == ["passage: uno", "passage: dos"]
    assert vectores.dtype == np.float32
    assert np.allclose(np.linalg.norm(vectores, axis=1), 1.0)


def test_prefijo_desconocido_se_rechaza():
    modelo = e5.E5(_Sesion(), _Tokenizador())
    with pytest.raises(ValueError):
        modelo.embeber(["x"], "otro")


def test_verificar_detecta_faltantes_y_huellas(tmp_path):
    manifiesto = {
        "onnx": "a.onnx",
        "sha256_onnx": hashlib.sha256(b"ok").hexdigest(),
        "vocabulario": "b.json",
        "sha256_vocabulario": "0" * 64,
    }
    (tmp_path / "a.onnx").write_bytes(b"ok")
    assert e5.verificar(tmp_path, manifiesto) == ["b.json: no está"]
    (tmp_path / "b.json").write_bytes(b"x")
    assert e5.verificar(tmp_path, manifiesto) == ["b.json: huella distinta"]


def test_cargar_falla_si_la_huella_no_coincide(tmp_path):
    with pytest.raises(e5.ModelosNoDisponibles):
        e5.E5.cargar(tmp_path)


def test_vector_ida_y_vuelta_a_bytes():
    v = np.arange(384, dtype=np.float32)
    assert np.array_equal(e5.desde_bytes(e5.a_bytes(v)), v)
