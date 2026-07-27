import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.reports.models import ReportStatus, ReportType
from apps.reports.tests.factories import ReportFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_any_authenticated_role_can_list_reports():
    ReportFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("report-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1


def test_generate_requires_noc_or_executive_or_above():
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("reports-generate"),
        {
            "report_type": ReportType.NETWORK_HEALTH,
            "period_start": "2026-01-01T00:00:00Z",
            "period_end": "2026-01-08T00:00:00Z",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_noc_can_generate_report(monkeypatch):
    from apps.reports import views

    monkeypatch.setattr(views.generate_report_task, "delay", lambda report_id: None)
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.post(
        reverse("reports-generate"),
        {
            "report_type": ReportType.NETWORK_HEALTH,
            "period_start": "2026-01-01T00:00:00Z",
            "period_end": "2026-01-08T00:00:00Z",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.data["status"] == ReportStatus.PENDING


def test_generate_rejects_invalid_period():
    from apps.reports import views

    client = _authed_client("exec", RoleChoices.EXECUTIVE)

    response = client.post(
        reverse("reports-generate"),
        {
            "report_type": ReportType.NETWORK_HEALTH,
            "period_start": "2026-01-08T00:00:00Z",
            "period_end": "2026-01-01T00:00:00Z",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_csv_export_rejects_incomplete_report():
    report = ReportFactory(status=ReportStatus.PENDING)
    client = _authed_client("viewer2", RoleChoices.READ_ONLY)

    response = client.get(reverse("report-export-csv", args=[report.pk]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_csv_export_returns_csv_for_completed_report():
    report = ReportFactory(
        status=ReportStatus.COMPLETED,
        data={"rows": [{"device_id": 1, "average_score": 85.0}], "summary": {}},
    )
    client = _authed_client("viewer3", RoleChoices.READ_ONLY)

    response = client.get(reverse("report-export-csv", args=[report.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response["Content-Type"] == "text/csv"
    content = response.content.decode()
    assert "device_id" in content
    assert "85.0" in content
