import pytest

from apps.automation.services import device_push
from apps.automation.services.device_push import DevicePushError
from apps.devices.tests.factories import DeviceFactory

pytestmark = pytest.mark.django_db


def test_build_commands_maps_known_fields():
    commands = device_push.build_commands({"tx_power_dbm": 28, "channel_width_mhz": 40})

    assert commands == [
        "mca-config set radio1.power 28",
        "mca-config set radio1.chwidth 40",
        "mca-config apply",
    ]


def test_build_commands_ignores_unknown_fields():
    assert device_push.build_commands({"unrelated_field": 1}) == []


def test_push_config_raises_without_ip_address():
    device = DeviceFactory(ip_address=None, mac_address=None)
    with pytest.raises(DevicePushError):
        device_push.push_config(device, {"tx_power_dbm": 28})


def test_push_config_raises_without_username(settings):
    settings.SSH_DEFAULT_USERNAME = ""
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)
    with pytest.raises(DevicePushError):
        device_push.push_config(device, {"tx_power_dbm": 28})


def test_push_config_sends_commands_over_ssh(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    settings.SSH_DEFAULT_PASSWORD = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    sent_commands = []

    class _FakeConnection:
        def send_command(self, command, **kwargs):
            sent_commands.append(command)
            return "OK"

        def disconnect(self):
            pass

    monkeypatch.setattr("apps.automation.services.device_push.ConnectHandler", lambda **kwargs: _FakeConnection())

    result = device_push.push_config(device, {"tx_power_dbm": 28})

    assert sent_commands == ["mca-config set radio1.power 28", "mca-config apply"]
    assert result["commands_sent"] == sent_commands


def test_push_config_raises_on_connection_failure(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    from netmiko.exceptions import NetmikoTimeoutException

    def _raise(**kwargs):
        raise NetmikoTimeoutException("timed out")

    monkeypatch.setattr("apps.automation.services.device_push.ConnectHandler", _raise)

    with pytest.raises(DevicePushError):
        device_push.push_config(device, {"tx_power_dbm": 28})


def test_read_current_radio_status_parses_output(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    class _FakeConnection:
        def send_command(self, command, **kwargs):
            assert command == "mca-status"
            return "wlan.freq=5600\nwlan.chanbw=40\n"

        def disconnect(self):
            pass

    monkeypatch.setattr("apps.automation.services.device_push.ConnectHandler", lambda **kwargs: _FakeConnection())

    values = device_push.read_current_radio_status(device)

    assert values["wlan.freq"] == "5600"
    assert values["wlan.chanbw"] == "40"


def test_read_current_radio_status_raises_on_empty_output(monkeypatch, settings):
    settings.SSH_DEFAULT_USERNAME = "ubnt"
    device = DeviceFactory(ip_address="10.0.0.5", mac_address=None)

    class _FakeConnection:
        def send_command(self, command, **kwargs):
            return ""

        def disconnect(self):
            pass

    monkeypatch.setattr("apps.automation.services.device_push.ConnectHandler", lambda **kwargs: _FakeConnection())

    with pytest.raises(DevicePushError):
        device_push.read_current_radio_status(device)
