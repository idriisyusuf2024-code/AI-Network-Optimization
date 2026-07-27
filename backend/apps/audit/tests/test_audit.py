import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.audit.models import AuditLog
from apps.audit.services import log_action

pytestmark = pytest.mark.django_db


def _authed_client(username, password="S3curePassw0rd!"):
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_log_action_persists_entry():
    user = UserFactory(username="kate")

    entry = log_action(actor=user, action="test.action", resource_type="Widget", resource_id="42")

    assert AuditLog.objects.filter(pk=entry.pk, action="test.action", resource_id="42").exists()


def test_login_writes_audit_log():
    UserFactory(username="leo", password="S3curePassw0rd!")
    client = APIClient()

    client.post(reverse("token-obtain"), {"username": "leo", "password": "S3curePassw0rd!"}, format="json")

    assert AuditLog.objects.filter(action="auth.login").exists()


def test_audit_log_api_restricted_to_admin_roles():
    UserFactory(username="mia", password="S3curePassw0rd!", role=RoleChoices.NOC_ENGINEER)
    client = _authed_client("mia")

    response = client.get(reverse("audit-log-list"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_executive_can_read_audit_log():
    UserFactory(username="nate", password="S3curePassw0rd!", role=RoleChoices.EXECUTIVE)
    client = _authed_client("nate")

    response = client.get(reverse("audit-log-list"))

    assert response.status_code == status.HTTP_200_OK
