import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, password="S3curePassw0rd!"):
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_read_only_role_cannot_manage_users():
    UserFactory(username="reader", password="S3curePassw0rd!", role=RoleChoices.READ_ONLY)
    client = _authed_client("reader")

    response = client.get(reverse("user-list"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_super_admin_can_manage_users():
    UserFactory(username="root", password="S3curePassw0rd!", role=RoleChoices.SUPER_ADMIN)
    client = _authed_client("root")

    response = client.get(reverse("user-list"))

    assert response.status_code == status.HTTP_200_OK


def test_user_role_is_mirrored_to_a_matching_group():
    user = UserFactory(username="hank", role=RoleChoices.RF_ENGINEER)

    assert user.groups.filter(name=RoleChoices.RF_ENGINEER).exists()
    assert user.groups.count() == 1
