from __future__ import annotations

import logging

import httpx
from django.conf import settings

from apps.devices.integrations.aircontrol.auth import (
    AirControlAuthStrategy,
    ApiKeyAuthStrategy,
    SessionLoginAuthStrategy,
)
from apps.devices.integrations.aircontrol.exceptions import AirControlConnectionError, AirControlNotConfiguredError

logger = logging.getLogger(__name__)


def build_auth_strategy_from_settings() -> AirControlAuthStrategy:
    if settings.AIRCONTROL_AUTH_MODE == "session":
        return SessionLoginAuthStrategy(settings.AIRCONTROL_USERNAME, settings.AIRCONTROL_PASSWORD)
    return ApiKeyAuthStrategy(settings.AIRCONTROL_API_KEY)


class AirControlClient:
    """Thin HTTP client wrapping the AirControl REST API. Authentication is
    injected via an `AirControlAuthStrategy` so the scheme can be swapped
    (API key header vs username/password session login) purely through
    configuration once the real AirControl auth mechanism is confirmed.

    Usage::

        with AirControlClient() as client:
            devices = client.list_devices()
    """

    def __init__(
        self,
        base_url: str | None = None,
        auth_strategy: AirControlAuthStrategy | None = None,
        timeout: float | None = None,
        verify_ssl: bool | None = None,
    ):
        self.base_url = settings.AIRCONTROL_BASE_URL if base_url is None else base_url
        if not self.base_url:
            raise AirControlNotConfiguredError(
                "AIRCONTROL_BASE_URL is not configured. Set it (and AIRCONTROL_API_KEY or "
                "AIRCONTROL_USERNAME/AIRCONTROL_PASSWORD) once real credentials are available."
            )
        self.auth_strategy = auth_strategy or build_auth_strategy_from_settings()
        self.timeout = settings.AIRCONTROL_TIMEOUT_SECONDS if timeout is None else timeout
        self.verify_ssl = settings.AIRCONTROL_VERIFY_SSL if verify_ssl is None else verify_ssl
        self._client: httpx.Client | None = None

    def __enter__(self) -> "AirControlClient":
        self._client = httpx.Client(base_url=self.base_url, timeout=self.timeout, verify=self.verify_ssl)
        try:
            self.auth_strategy.apply(self._client)
        except httpx.HTTPError as exc:
            self._client.close()
            raise AirControlConnectionError(str(exc)) from exc
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        if self._client is None:
            raise RuntimeError("AirControlClient must be used as a context manager: `with AirControlClient() as c`.")
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise AirControlConnectionError(str(exc)) from exc
        if response.status_code >= 400:
            raise AirControlConnectionError(
                f"AirControl API returned HTTP {response.status_code} for {method} {path}: {response.text[:300]}"
            )
        return response

    def test_connection(self) -> bool:
        self._request("GET", "/api/devices", params={"limit": 1})
        return True

    def list_devices(self) -> list[dict]:
        response = self._request("GET", "/api/devices")
        return self._normalize_list_response(response)

    def list_sites(self) -> list[dict]:
        """AirControl groups devices under named "Sites" (location
        groupings) — these map to our `TowerSite`. Endpoint path is a
        best-effort guess following AirControl's documented convention for
        `/api/devices`; confirm/adjust once real API access is available.
        """
        response = self._request("GET", "/api/sites")
        return self._normalize_list_response(response)

    @staticmethod
    def _normalize_list_response(response: httpx.Response) -> list[dict]:
        payload = response.json()
        # AirControl's documented API may return either a bare list or an
        # envelope such as {"data": [...]}; normalize to a plain list.
        if isinstance(payload, dict):
            return payload.get("data", [])
        return payload

    def get_device(self, external_id: str) -> dict:
        response = self._request("GET", f"/api/devices/{external_id}")
        return response.json()
