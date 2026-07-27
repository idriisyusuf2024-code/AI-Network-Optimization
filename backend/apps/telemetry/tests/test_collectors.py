import httpx
import pytest
import respx

from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.collectors.aircontrol import AirControlTelemetryCollector
from apps.telemetry.collectors.snmp import SNMPTelemetryCollector
from apps.telemetry.collectors.ssh import SSHTelemetryCollector, parse_mca_status
from apps.telemetry.models import TelemetrySource

pytestmark = pytest.mark.django_db

BASE_URL = "https://aircontrol.example.com"


@respx.mock
def test_aircontrol_collector_maps_known_fields(settings):
    settings.AIRCONTROL_BASE_URL = BASE_URL
    settings.AIRCONTROL_API_KEY = "test-key"
    device = DeviceFactory(external_aircontrol_id="ac-1", mac_address=None)
    respx.get(f"{BASE_URL}/api/devices").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "ac-1",
                    "status": "online",
                    "rssi": -55,
                    "ccq": 98.2,
                    "cpu": 14.0,
                    "clients": 3,
                    "uptime": 123456,
                }
            ],
        )
    )

    collector = AirControlTelemetryCollector()
    results = collector.collect_batch([device])

    reading = results[device.pk]
    assert reading.status == "online"
    assert reading.rssi_dbm == -55
    assert reading.ccq_percent == 98.2
    assert reading.cpu_percent == 14.0
    assert reading.connected_clients == 3
    assert reading.uptime_seconds == 123456


@respx.mock
def test_aircontrol_collector_skips_unmatched_devices(settings):
    settings.AIRCONTROL_BASE_URL = BASE_URL
    settings.AIRCONTROL_API_KEY = "test-key"
    device = DeviceFactory(external_aircontrol_id="ac-known", mac_address=None)
    respx.get(f"{BASE_URL}/api/devices").mock(
        return_value=httpx.Response(200, json=[{"id": "ac-unknown", "status": "online"}])
    )

    collector = AirControlTelemetryCollector()
    results = collector.collect_batch([device])

    assert results == {}


def test_aircontrol_collector_degrades_gracefully_when_unconfigured(settings):
    settings.AIRCONTROL_BASE_URL = ""
    device = DeviceFactory(external_aircontrol_id="ac-1", mac_address=None)

    collector = AirControlTelemetryCollector()
    results = collector.collect_batch([device])

    assert results == {}


def test_snmp_collector_source_is_snmp():
    assert SNMPTelemetryCollector().source == TelemetrySource.SNMP


def test_snmp_collector_returns_none_without_ip_address():
    device = DeviceFactory(ip_address=None, mac_address=None)

    assert SNMPTelemetryCollector().collect(device) is None


def test_ssh_collector_returns_none_without_username(settings):
    settings.SSH_DEFAULT_USERNAME = ""
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    assert SSHTelemetryCollector().collect(device) is None


def test_ssh_collector_parses_output_from_netmiko(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    settings.SSH_DEFAULT_PASSWORD = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    class _FakeConnection:
        disconnected = False

        def send_command(self, command, **kwargs):
            assert command == "mca-status"
            return "wlan.freq=5500\nwlan.signal=-58\nwlan.ccq=97\n"

        def disconnect(self):
            self.disconnected = True

    fake_connection = _FakeConnection()
    monkeypatch.setattr("apps.telemetry.collectors.ssh.ConnectHandler", lambda **kwargs: fake_connection)

    reading = SSHTelemetryCollector().collect(device)

    assert reading is not None
    assert reading.frequency_mhz == 5500
    assert reading.rssi_dbm == -58
    assert reading.ccq_percent == 97.0
    assert fake_connection.disconnected is True


def test_ssh_collector_returns_none_on_connection_failure(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    from netmiko.exceptions import NetmikoTimeoutException

    def _raise_timeout(**kwargs):
        raise NetmikoTimeoutException("timed out")

    monkeypatch.setattr("apps.telemetry.collectors.ssh.ConnectHandler", _raise_timeout)

    assert SSHTelemetryCollector().collect(device) is None


def test_parse_mca_status_extracts_key_value_pairs():
    output = """
    wlan.freq=5500
    wlan.signal=-58
    wlan.ccq=97
    junk line without equals
    host.uptime="86400"
    """

    values = parse_mca_status(output)

    assert values["wlan.freq"] == "5500"
    assert values["wlan.signal"] == "-58"
    assert values["wlan.ccq"] == "97"
    assert values["host.uptime"] == "86400"
    assert "junk line without equals" not in values
