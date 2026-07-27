import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_network_overview_available_to_any_authenticated_role():
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("dashboard-network-overview"))

    assert response.status_code == status.HTTP_200_OK
    assert "devices_by_status" in response.data


def test_executive_summary_requires_executive_or_above():
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("dashboard-executive-summary"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_executive_can_access_executive_summary():
    client = _authed_client("exec", RoleChoices.EXECUTIVE)

    response = client.get(reverse("dashboard-executive-summary"))

    assert response.status_code == status.HTTP_200_OK
    assert "total_subscribers" in response.data


def test_noc_alerts_requires_noc_or_above():
    client = _authed_client("readonly", RoleChoices.READ_ONLY)

    response = client.get(reverse("dashboard-noc-alerts"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_noc_can_access_noc_alerts():
    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("dashboard-noc-alerts"))

    assert response.status_code == status.HTTP_200_OK
    assert "unresolved_rf_events" in response.data


def test_analyze_requires_noc_or_rf_engineer_or_above():
    client = _authed_client("exec2", RoleChoices.EXECUTIVE)

    response = client.post(reverse("dashboard-analyze"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_analyze_forbidden_for_read_only():
    client = _authed_client("readonly2", RoleChoices.READ_ONLY)

    response = client.post(reverse("dashboard-analyze"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_trigger_analysis(monkeypatch):
    from apps.dashboard import views

    monkeypatch.setattr(
        views,
        "analyze_network_health",
        lambda: {"summary": "All quiet.", "faulty_devices": []},
    )
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.post(reverse("dashboard-analyze"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["available"] is True
    assert response.data["summary"] == "All quiet."
    assert response.data["faulty_devices"] == []


def test_analyze_reports_unavailable_when_gemini_returns_none(monkeypatch):
    from apps.dashboard import views

    monkeypatch.setattr(views, "analyze_network_health", lambda: None)
    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)

    response = client.post(reverse("dashboard-analyze"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["available"] is False


def test_analyze_logs_audit_entry(monkeypatch):
    from apps.dashboard import views

    monkeypatch.setattr(views, "analyze_network_health", lambda: {"summary": "ok", "faulty_devices": []})
    client = _authed_client("noc4", RoleChoices.NOC_ENGINEER)

    client.post(reverse("dashboard-analyze"))

    from apps.audit.models import AuditLog

    assert AuditLog.objects.filter(action="dashboard.ai_analysis_triggered").exists()
