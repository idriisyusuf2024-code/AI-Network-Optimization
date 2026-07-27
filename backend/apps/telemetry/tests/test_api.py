import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.models import TelemetrySource
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_any_authenticated_role_can_list_telemetry():
    TelemetryReadingFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("telemetry-list"))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["results"]) == 1
    assert "next" in response.data  # cursor pagination shape, not page-number


def test_filter_by_device():
    matching_reading = TelemetryReadingFactory()
    TelemetryReadingFactory()  # different device, should be excluded
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("telemetry-list"), {"device": matching_reading.device_id})

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["results"]) == 1
    assert response.data["results"][0]["id"] == matching_reading.id


def test_filter_by_source():
    TelemetryReadingFactory(source=TelemetrySource.SNMP)
    TelemetryReadingFactory(source=TelemetrySource.AIRCONTROL)
    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("telemetry-list"), {"source": TelemetrySource.SNMP})

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["results"]) == 1
    assert response.data["results"][0]["source"] == TelemetrySource.SNMP


def test_collect_endpoint_requires_noc_or_above():
    client = _authed_client("ops", RoleChoices.OPERATIONS)

    response = client.post(reverse("telemetry-collect"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_collect_endpoint_enqueues_task(monkeypatch):
    from apps.telemetry import views

    class _FakeAsyncResult:
        id = "fake-telemetry-task-id"

    monkeypatch.setattr(views.collect_via_aircontrol_task, "delay", lambda: _FakeAsyncResult())

    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("telemetry-collect"))

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.data["task_id"] == "fake-telemetry-task-id"


def test_device_latest_telemetry_returns_most_recent_reading():
    device = DeviceFactory()
    TelemetryReadingFactory(device=device, rssi_dbm=-70)
    newest = TelemetryReadingFactory(device=device, rssi_dbm=-40)
    client = _authed_client("exec", RoleChoices.EXECUTIVE)

    response = client.get(reverse("device-latest-telemetry", args=[device.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["id"] == newest.id
    assert response.data["rssi_dbm"] == -40


def test_device_latest_telemetry_404_when_no_readings():
    device = DeviceFactory()
    client = _authed_client("exec2", RoleChoices.EXECUTIVE)

    response = client.get(reverse("device-latest-telemetry", args=[device.pk]))

    assert response.status_code == status.HTTP_404_NOT_FOUND
