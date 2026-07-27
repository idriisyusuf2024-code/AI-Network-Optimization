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
    """Dotted `wlan.*` key style — never confirmed against real hardware,
    kept only as a documented fallback in `_KEY_ALIASES` for possibly-older
    AirOS firmware. See `test_ssh_collector_parses_real_rocket_prism_5ac_output`
    for the confirmed-real-hardware case.
    """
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


def test_ssh_collector_parses_real_rocket_prism_5ac_output(monkeypatch, settings):
    """Regression fixture captured verbatim from a real Rocket Prism 5AC
    Gen2 (firmware XC.qca955x.v8.7.17.48152.250620.2132) via live SSH
    during AWNOS live-network onboarding — confirms the flat camelCase
    key names `_KEY_ALIASES` maps as its primary (non-fallback) aliases.
    Notably this firmware reports no `ccq`-style key at all.
    """
    settings.SSH_DEFAULT_USERNAME = "admin"
    settings.SSH_DEFAULT_PASSWORD = "real-password"
    device = DeviceFactory(ip_address="10.98.1.6", mac_address=None)

    raw_output = "\n".join(
        f"{key}={value}"
        for key, value in {
            "evm": "24",
            "cinr": "23",
            "freq": "5335",
            "noise": "-75",
            "chanbw": "20",
            "signal": "-60",
            "uptime": "796854",
            "cpuUsage": "100.0",
            "memFree": "78384",
            "memTotal": "126932",
            "wlanRxRate": "91.9",
            "wlanTxRate": "158.9",
            "chain0Signal": "-64",
            "chain1Signal": "-66",
            "wlanConnections": "18",
        }.items()
    )

    class _FakeConnection:
        disconnected = False

        def send_command(self, command, **kwargs):
            assert command == "mca-status"
            return raw_output

        def disconnect(self):
            self.disconnected = True

    fake_connection = _FakeConnection()
    monkeypatch.setattr("apps.telemetry.collectors.ssh.ConnectHandler", lambda **kwargs: fake_connection)

    reading = SSHTelemetryCollector().collect(device)

    assert reading is not None
    assert reading.frequency_mhz == 5335
    assert reading.channel_width_mhz == 20
    assert reading.noise_floor_dbm == -75
    assert reading.rssi_dbm == -60
    assert reading.snr_db == 23.0
    assert reading.ccq_percent is None
    assert reading.tx_rate_mbps == 158.9
    assert reading.rx_rate_mbps == 91.9
    assert reading.cpu_percent == 100.0
    assert reading.memory_percent == pytest.approx(38.2, abs=0.1)
    assert reading.connected_clients == 18
    assert reading.signal_chains == [-64, -66]
    assert reading.uptime_seconds == 796854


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
