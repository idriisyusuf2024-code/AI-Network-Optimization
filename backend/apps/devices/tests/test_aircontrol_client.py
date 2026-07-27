import httpx
import pytest
import respx

from apps.devices.integrations.aircontrol.auth import ApiKeyAuthStrategy, SessionLoginAuthStrategy
from apps.devices.integrations.aircontrol.client import AirControlClient
from apps.devices.integrations.aircontrol.exceptions import (
    AirControlAuthError,
    AirControlConnectionError,
    AirControlNotConfiguredError,
)

BASE_URL = "https://aircontrol.example.com"


def test_client_raises_when_base_url_not_configured(settings):
    settings.AIRCONTROL_BASE_URL = ""
    with pytest.raises(AirControlNotConfiguredError):
        AirControlClient()


@respx.mock
def test_list_devices_normalizes_envelope_response(settings):
    settings.AIRCONTROL_BASE_URL = BASE_URL
    respx.get(f"{BASE_URL}/api/devices").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "1", "name": "AP-1"}]})
    )

    with AirControlClient(auth_strategy=ApiKeyAuthStrategy("test-key")) as client:
        devices = client.list_devices()

    assert devices == [{"id": "1", "name": "AP-1"}]


@respx.mock
def test_list_devices_accepts_bare_list_response(settings):
    settings.AIRCONTROL_BASE_URL = BASE_URL
    respx.get(f"{BASE_URL}/api/devices").mock(return_value=httpx.Response(200, json=[{"id": "2"}]))

    with AirControlClient(auth_strategy=ApiKeyAuthStrategy("test-key")) as client:
        devices = client.list_devices()

    assert devices == [{"id": "2"}]


@respx.mock
def test_client_raises_connection_error_on_http_failure(settings):
    settings.AIRCONTROL_BASE_URL = BASE_URL
    respx.get(f"{BASE_URL}/api/devices").mock(return_value=httpx.Response(500, text="boom"))

    with pytest.raises(AirControlConnectionError):
        with AirControlClient(auth_strategy=ApiKeyAuthStrategy("test-key")) as client:
            client.list_devices()


def test_api_key_auth_strategy_sets_header():
    client = httpx.Client(base_url=BASE_URL)
    ApiKeyAuthStrategy("secret-key", header_name="X-API-Key").apply(client)

    assert client.headers["X-API-Key"] == "secret-key"
    client.close()


@respx.mock
def test_session_login_auth_strategy_raises_on_failed_login():
    respx.post(f"{BASE_URL}/api/login").mock(return_value=httpx.Response(401))
    client = httpx.Client(base_url=BASE_URL)

    with pytest.raises(AirControlAuthError):
        SessionLoginAuthStrategy("user", "pass").apply(client)

    client.close()


@respx.mock
def test_session_login_auth_strategy_succeeds():
    respx.post(f"{BASE_URL}/api/login").mock(return_value=httpx.Response(200, json={"ok": True}))
    client = httpx.Client(base_url=BASE_URL)

    SessionLoginAuthStrategy("user", "pass").apply(client)  # should not raise

    client.close()
