class AirControlError(Exception):
    """Base exception for all AirControl connector failures."""


class AirControlNotConfiguredError(AirControlError):
    """Raised when AIRCONTROL_BASE_URL is not set — the connector cannot run
    until real credentials/endpoint are supplied via environment variables.
    """


class AirControlAuthError(AirControlError):
    """Raised when authentication with AirControl fails."""


class AirControlConnectionError(AirControlError):
    """Raised when AirControl is unreachable or returns a transport/HTTP-level error."""
