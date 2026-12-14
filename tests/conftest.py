"""Fixtures comunes: cuentas ficticias con los dos roles."""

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
