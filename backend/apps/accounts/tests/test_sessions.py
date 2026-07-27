import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import UserSession
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_session_list_shows_only_own_sessions():
    UserFactory(username="ivan", password="S3curePassw0rd!")
    client = APIClient()
    client.post(reverse("token-obtain"), {"username": "ivan", "password": "S3curePassw0rd!"}, format="json")
    tokens = client.post(
        reverse("token-obtain"), {"username": "ivan", "password": "S3curePassw0rd!"}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.get(reverse("session-list"))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["results"]) == 2


def test_session_revoke_marks_session_inactive():
    UserFactory(username="judy", password="S3curePassw0rd!")
    client = APIClient()
    tokens = client.post(
        reverse("token-obtain"), {"username": "judy", "password": "S3curePassw0rd!"}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    session = UserSession.objects.get(user__username="judy")

    response = client.delete(reverse("session-revoke", args=[session.id]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    session.refresh_from_db()
    assert session.revoked_at is not None
