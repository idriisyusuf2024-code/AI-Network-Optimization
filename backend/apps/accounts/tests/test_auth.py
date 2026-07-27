import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import LoginHistory, RoleChoices, UserSession
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_token_obtain_with_valid_credentials_succeeds():
    UserFactory(username="alice", password="S3curePassw0rd!", role=RoleChoices.NOC_ENGINEER)
    client = APIClient()

    response = client.post(
        reverse("token-obtain"), {"username": "alice", "password": "S3curePassw0rd!"}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    assert "access" in response.data
    assert "refresh" in response.data
    assert UserSession.objects.filter(user__username="alice").count() == 1
    assert LoginHistory.objects.filter(username_attempted="alice", was_successful=True).count() == 1


def test_token_obtain_with_invalid_password_fails_and_is_logged():
    UserFactory(username="bob", password="S3curePassw0rd!")
    client = APIClient()

    response = client.post(
        reverse("token-obtain"), {"username": "bob", "password": "wrong"}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert LoginHistory.objects.filter(username_attempted="bob", was_successful=False).exists()


def test_logout_blacklists_refresh_token_and_revokes_session():
    UserFactory(username="carol", password="S3curePassw0rd!")
    client = APIClient()
    tokens = client.post(
        reverse("token-obtain"), {"username": "carol", "password": "S3curePassw0rd!"}, format="json"
    ).data

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    response = client.post(reverse("logout"), {"refresh": tokens["refresh"]}, format="json")

    assert response.status_code == status.HTTP_205_RESET_CONTENT
    session = UserSession.objects.get(user__username="carol")
    assert session.revoked_at is not None


def test_me_endpoint_returns_current_user():
    user = UserFactory(username="dave", password="S3curePassw0rd!", role=RoleChoices.RF_ENGINEER)
    client = APIClient()
    tokens = client.post(
        reverse("token-obtain"), {"username": "dave", "password": "S3curePassw0rd!"}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.get(reverse("me"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["username"] == "dave"
    assert response.data["role"] == RoleChoices.RF_ENGINEER
