import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.devices.models import Device
from apps.devices.tests.factories import DeviceFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_list_devices_includes_related_names():
    device = DeviceFactory()
    client = _authed_client("obs", RoleChoices.EXECUTIVE)

    response = client.get(reverse("device-list"))

    assert response.status_code == status.HTTP_200_OK
    result = response.data["results"][0]
    assert result["sector_name"] == device.sector.name
    assert result["tower_site_name"] == device.sector.tower_site.name


def test_read_only_cannot_create_device():
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.post(reverse("device-list"), {"name": "New Device", "hardware_model": "rocket_m5"}, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_operations_can_create_device():
    client = _authed_client("ops", RoleChoices.OPERATIONS)

    response = client.post(
        reverse("device-list"),
        {"name": "New Device", "hardware_model": "rocket_m5", "mac_address": "11:22:33:44:55:66"},
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert Device.objects.filter(mac_address="11:22:33:44:55:66").exists()


def test_sync_endpoint_requires_noc_or_above():
    client = _authed_client("ops2", RoleChoices.OPERATIONS)

    response = client.post(reverse("device-sync"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_sync_endpoint_enqueues_task(monkeypatch):
    from apps.devices import views

    class _FakeAsyncResult:
        id = "fake-task-id"

    monkeypatch.setattr(views.sync_aircontrol_devices_task, "delay", lambda: _FakeAsyncResult())

    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("device-sync"))

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.data["task_id"] == "fake-task-id"


def test_poll_endpoint_requires_noc_or_above():
    device = DeviceFactory()
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.post(reverse("device-poll", args=[device.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_poll_endpoint_returns_reading_on_success(monkeypatch):
    from apps.devices import views
    from apps.telemetry.collectors.base import CollectedReading
    from apps.telemetry.services.ingestion import record_reading

    device = DeviceFactory()
    real_reading = record_reading(device, CollectedReading(status="online", rssi_dbm=-55), source="snmp")
    monkeypatch.setattr(views, "poll_device", lambda dev, method=None: real_reading)

    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("device-poll", args=[device.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["rssi_dbm"] == -55


def test_poll_endpoint_reports_unreachable_device(monkeypatch):
    from apps.devices import views

    device = DeviceFactory()
    monkeypatch.setattr(views, "poll_device", lambda dev, method=None: None)

    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("device-poll", args=[device.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["collected"] is False


def test_poll_endpoint_rejects_invalid_method():
    device = DeviceFactory()
    client = _authed_client("noc4", RoleChoices.NOC_ENGINEER)

    response = client.post(reverse("device-poll", args=[device.pk]), {"method": "bogus"}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
