from __future__ import annotations

import abc

import httpx

from apps.devices.integrations.aircontrol.exceptions import AirControlAuthError


class AirControlAuthStrategy(abc.ABC):
    """Strategy interface so the connector can support either an API-key
    header or a username/password session login without callers caring
    which one is configured. The exact auth scheme AirControl expects
    hasn't been confirmed yet — both are implemented, selected at runtime
    via `AIRCONTROL_AUTH_MODE`.
    """

    @abc.abstractmethod
    def apply(self, client: httpx.Client) -> None:
        """Mutate `client` (headers/cookies) so subsequent requests are authenticated."""
        raise NotImplementedError


class ApiKeyAuthStrategy(AirControlAuthStrategy):
    def __init__(self, api_key: str, header_name: str = "X-API-Key"):
        self.api_key = api_key
        self.header_name = header_name

    def apply(self, client: httpx.Client) -> None:
        if not self.api_key:
            raise AirControlAuthError("AIRCONTROL_API_KEY is not set but AIRCONTROL_AUTH_MODE=api_key.")
        client.headers[self.header_name] = self.api_key


class SessionLoginAuthStrategy(AirControlAuthStrategy):
    def __init__(self, username: str, password: str, login_path: str = "/api/login"):
        self.username = username
        self.password = password
        self.login_path = login_path

    def apply(self, client: httpx.Client) -> None:
        if not self.username or not self.password:
            raise AirControlAuthError(
                "AIRCONTROL_USERNAME/AIRCONTROL_PASSWORD are not set but AIRCONTROL_AUTH_MODE=session."
            )
        response = client.post(self.login_path, json={"username": self.username, "password": self.password})
        if response.status_code >= 400:
            raise AirControlAuthError(f"AirControl session login failed: HTTP {response.status_code}")
        # The session cookie AirControl sets on login is retained automatically
        # by httpx.Client for the remainder of this client's requests.
