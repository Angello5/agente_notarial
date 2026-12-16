"""Fixtures comunes: cuentas ficticias con los dos roles y un doble de e5."""

import hashlib

import numpy as np
import pytest


@pytest.fixture
def usuario_ficticio(db):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    user = get_user_model().objects.create_user(username="usuario_ficticio")
    user.groups.add(Group.objects.get(name="Usuario"))
    return user


@pytest.fixture
def administrador_ficticio(db):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    user = get_user_model().objects.create_user(
        username="administrador_ficticio",
        is_staff=True,
    )
    user.groups.add(Group.objects.get(name="Administrador"))
    return user


def vector_ficticio(texto):
    """Vector determinista y normalizado: textos con palabras comunes se parecen."""
    v = np.zeros(384, dtype=np.float32)
    for palabra in texto.lower().split():
        v[int(hashlib.sha256(palabra.encode()).hexdigest(), 16) % 384] += 1
    return v / (np.linalg.norm(v) or 1)


@pytest.fixture
def e5_doble(monkeypatch):
    """Sustituye e5 por vectores de bolsa de palabras; cuenta los textos embebidos."""
    llamados = []

    def embeber(textos, prefijo):
        llamados.extend(textos)
        return np.stack([vector_ficticio(t) for t in textos])

    monkeypatch.setattr("agente.services.embeber", embeber)
    from agente import services

    services._alias.cache_clear()
    yield llamados
    services._alias.cache_clear()
