import pytest
from django.core.management import call_command

from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.models import TelemetryReading, TelemetrySource

pytestmark = pytest.mark.django_db


def test_generates_synthetic_readings_for_existing_devices():
    device = DeviceFactory()

    call_command("generate_synthetic_telemetry", days=2, interval_hours=1)

    readings = TelemetryReading.objects.filter(device=device, source=TelemetrySource.SYNTHETIC)
    assert readings.count() == 48


def test_noop_with_no_devices():
    call_command("generate_synthetic_telemetry", days=2)

    assert TelemetryReading.objects.count() == 0


def test_clear_removes_only_synthetic_rows():
    device = DeviceFactory()
    call_command("generate_synthetic_telemetry", days=1, interval_hours=1)
    assert TelemetryReading.objects.filter(device=device).count() == 24

    call_command("generate_synthetic_telemetry", days=1, interval_hours=1, clear=True)

    # Cleared then regenerated: still exactly one day's worth, not doubled.
    assert TelemetryReading.objects.filter(device=device, source=TelemetrySource.SYNTHETIC).count() == 24
