import pytest

from apps.devices.models import DeviceStatus
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.collectors.base import CollectedReading
from apps.telemetry.models import TelemetryReading, TelemetrySource
from apps.telemetry.services.ingestion import (
    collect_and_record_all_via_aircontrol,
    collect_and_record_via_snmp_ssh,
    poll_device,
    record_reading,
)

pytestmark = pytest.mark.django_db


class _FakeAirControlCollector:
    source = TelemetrySource.AIRCONTROL

    def __init__(self, readings_by_device_id):
        self._readings_by_device_id = readings_by_device_id

    def collect_batch(self, devices):
        return {d.pk: self._readings_by_device_id[d.pk] for d in devices if d.pk in self._readings_by_device_id}


class _FakeCollector:
    """Fake `TelemetryCollector`: returns `reading` for any device, or
    `None` for every device if `reading` is `None`, matching the real
    collectors' return-`None`-when-unreachable convention.
    """

    def __init__(self, source, reading):
        self.source = source
        self._reading = reading
        self.calls = 0

    def collect(self, device):
        self.calls += 1
        return self._reading


def test_record_reading_persists_metrics_and_updates_device():
    device = DeviceFactory(status=DeviceStatus.UNKNOWN, firmware_version="")
    reading = CollectedReading(status="online", rssi_dbm=-60, ccq_percent=95.0, firmware_version="8.7.11")

    telemetry_reading = record_reading(device, reading, source=TelemetrySource.AIRCONTROL)

    assert TelemetryReading.objects.filter(pk=telemetry_reading.pk, device=device).exists()
    assert telemetry_reading.rssi_dbm == -60
    assert telemetry_reading.status == DeviceStatus.ONLINE

    device.refresh_from_db()
    assert device.status == DeviceStatus.ONLINE
    assert device.firmware_version == "8.7.11"
    assert device.last_seen_at is not None


def test_record_reading_leaves_status_alone_when_unknown():
    device = DeviceFactory(status=DeviceStatus.ONLINE)
    reading = CollectedReading(status="unknown")

    record_reading(device, reading, source=TelemetrySource.SNMP)

    device.refresh_from_db()
    assert device.status == DeviceStatus.ONLINE


def test_collect_and_record_all_via_aircontrol_records_matched_devices(monkeypatch):
    device = DeviceFactory(external_aircontrol_id="ac-1")
    DeviceFactory(external_aircontrol_id="")  # not AirControl-managed, should be excluded entirely

    fake_collector = _FakeAirControlCollector({device.pk: CollectedReading(status="online", rssi_dbm=-50)})
    monkeypatch.setattr(
        "apps.telemetry.collectors.aircontrol.AirControlTelemetryCollector",
        lambda *args, **kwargs: fake_collector,
    )

    result = collect_and_record_all_via_aircontrol()

    assert result == {"recorded": 1, "skipped": 0, "total": 1}
    assert TelemetryReading.objects.filter(device=device).count() == 1


def test_collect_and_record_all_via_aircontrol_dry_run_does_not_write(monkeypatch):
    device = DeviceFactory(external_aircontrol_id="ac-1")
    fake_collector = _FakeAirControlCollector({device.pk: CollectedReading(status="online")})
    monkeypatch.setattr(
        "apps.telemetry.collectors.aircontrol.AirControlTelemetryCollector",
        lambda *args, **kwargs: fake_collector,
    )

    result = collect_and_record_all_via_aircontrol(dry_run=True)

    assert result == {"recorded": 1, "skipped": 0, "total": 1}
    assert TelemetryReading.objects.count() == 0


def test_collect_and_record_all_via_aircontrol_noop_with_no_devices():
    result = collect_and_record_all_via_aircontrol()

    assert result == {"recorded": 0, "skipped": 0, "total": 0}


def test_poll_device_tries_snmp_first_and_skips_ssh_on_success(monkeypatch):
    device = DeviceFactory()
    snmp = _FakeCollector(TelemetrySource.SNMP, CollectedReading(status="online", rssi_dbm=-55))
    ssh = _FakeCollector(TelemetrySource.SSH, CollectedReading(status="online", rssi_dbm=-60))
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: snmp)
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: ssh)

    reading = poll_device(device)

    assert reading is not None
    assert reading.source == TelemetrySource.SNMP
    assert reading.rssi_dbm == -55
    assert ssh.calls == 0


def test_poll_device_falls_back_to_ssh_when_snmp_unreachable(monkeypatch):
    device = DeviceFactory()
    snmp = _FakeCollector(TelemetrySource.SNMP, None)
    ssh = _FakeCollector(TelemetrySource.SSH, CollectedReading(status="online", rssi_dbm=-60))
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: snmp)
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: ssh)

    reading = poll_device(device)

    assert reading is not None
    assert reading.source == TelemetrySource.SSH
    assert reading.rssi_dbm == -60


def test_poll_device_returns_none_when_both_unreachable(monkeypatch):
    device = DeviceFactory()
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: _FakeCollector(TelemetrySource.SNMP, None))
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: _FakeCollector(TelemetrySource.SSH, None))

    reading = poll_device(device)

    assert reading is None
    assert TelemetryReading.objects.count() == 0


def test_poll_device_respects_explicit_method(monkeypatch):
    device = DeviceFactory()
    snmp = _FakeCollector(TelemetrySource.SNMP, CollectedReading(status="online"))
    ssh = _FakeCollector(TelemetrySource.SSH, CollectedReading(status="online"))
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: snmp)
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: ssh)

    reading = poll_device(device, method="ssh")

    assert reading is not None
    assert reading.source == TelemetrySource.SSH
    assert snmp.calls == 0


def test_collect_and_record_via_snmp_ssh_only_includes_non_aircontrol_devices_with_ip(monkeypatch):
    covered = DeviceFactory(external_aircontrol_id="", ip_address="10.0.0.5")
    DeviceFactory(external_aircontrol_id="ac-1", ip_address="10.0.0.6")  # AirControl-managed, excluded
    DeviceFactory(external_aircontrol_id="", ip_address=None)  # no IP, excluded

    snmp = _FakeCollector(TelemetrySource.SNMP, CollectedReading(status="online", rssi_dbm=-50))
    ssh = _FakeCollector(TelemetrySource.SSH, None)
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: snmp)
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: ssh)

    result = collect_and_record_via_snmp_ssh()

    assert result == {"recorded": 1, "skipped": 0, "total": 1}
    assert TelemetryReading.objects.filter(device=covered).count() == 1


def test_collect_and_record_via_snmp_ssh_dry_run_does_not_write(monkeypatch):
    DeviceFactory(external_aircontrol_id="", ip_address="10.0.0.5")
    snmp = _FakeCollector(TelemetrySource.SNMP, CollectedReading(status="online"))
    monkeypatch.setattr("apps.telemetry.collectors.snmp.SNMPTelemetryCollector", lambda: snmp)
    monkeypatch.setattr("apps.telemetry.collectors.ssh.SSHTelemetryCollector", lambda: _FakeCollector(TelemetrySource.SSH, None))

    result = collect_and_record_via_snmp_ssh(dry_run=True)

    assert result == {"recorded": 1, "skipped": 0, "total": 1}
    assert TelemetryReading.objects.count() == 0


def test_collect_and_record_via_snmp_ssh_noop_with_no_devices():
    result = collect_and_record_via_snmp_ssh()

    assert result == {"recorded": 0, "skipped": 0, "total": 0}
