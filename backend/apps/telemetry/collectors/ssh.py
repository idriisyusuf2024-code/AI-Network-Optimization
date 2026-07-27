from __future__ import annotations

import logging
import re

from django.conf import settings
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoBaseException
from paramiko.ssh_exception import SSHException

from apps.telemetry.collectors.base import CollectedReading, TelemetryCollector
from apps.telemetry.models import TelemetrySource

logger = logging.getLogger(__name__)

# AirOS's `mca-status` CLI command prints parseable `key=value` lines — a
# well-known technique among open-source Ubiquiti/AirMax monitoring tools.
# Reasonably confident these keys exist on AirOS radios; confirm the exact
# key names against a real Rocket/NanoBeam/LiteBeam once SSH access is
# available (run `mca-status` manually over SSH and compare).
_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "frequency_mhz": ("wlan.freq", "wireless.frequency"),
    "channel_width_mhz": ("wlan.chanbw", "wireless.chanbw"),
    "noise_floor_dbm": ("wlan.noisef", "wireless.noisef"),
    "rssi_dbm": ("wlan.signal", "wireless.rssi"),
    "ccq_percent": ("wlan.ccq", "wireless.ccq"),
    "tx_rate_mbps": ("wlan.txrate", "wireless.txrate"),
    "rx_rate_mbps": ("wlan.rxrate", "wireless.rxrate"),
    "uptime_seconds": ("host.uptime", "sys.uptime"),
}

_KV_LINE_RE = re.compile(r"^([\w.]+)=(.*)$")

# EdgeSwitch has its own dedicated netmiko driver (`ubiquiti_edgeswitch`,
# Cisco-like CLI) and could be added the same way this collector handles
# AirOS once its CLI output format is confirmed against a real unit — for
# now it's handled by SNMPTelemetryCollector instead.


def parse_mca_status(output: str) -> dict[str, str]:
    values = {}
    for line in output.splitlines():
        match = _KV_LINE_RE.match(line.strip())
        if match:
            values[match.group(1)] = match.group(2).strip().strip('"')
    return values


def _first_present(values: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        if values.get(key):
            return values[key]
    return None


class SSHTelemetryCollector(TelemetryCollector):
    """Fallback collector for AirOS radios AirControl doesn't cover. Uses
    netmiko's generic `linux` driver — AirOS runs a BusyBox-like shell
    rather than a proper network-OS CLI, so the vendor-specific drivers
    netmiko ships (Cisco, Juniper, etc.) don't apply here; `linux` is
    netmiko's driver for exactly this kind of generic Unix SSH target.
    """

    source = TelemetrySource.SSH

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        port: int | None = None,
        timeout: int | None = None,
    ):
        self.username = username or settings.SSH_DEFAULT_USERNAME
        self.password = password or settings.SSH_DEFAULT_PASSWORD
        self.port = port or settings.SSH_PORT
        self.timeout = timeout or settings.SSH_TIMEOUT_SECONDS

    def collect(self, device) -> CollectedReading | None:
        if not device.ip_address or not self.username:
            return None

        connection = None
        try:
            connection = ConnectHandler(
                device_type="linux",
                host=device.ip_address,
                username=self.username,
                password=self.password,
                port=self.port,
                conn_timeout=self.timeout,
                timeout=self.timeout,
            )
            output = connection.send_command("mca-status", read_timeout=self.timeout)
        except (NetmikoBaseException, SSHException, OSError) as exc:
            logger.warning("SSH collection failed for device %s (%s): %s", device.pk, device.ip_address, exc)
            return None
        finally:
            if connection is not None:
                connection.disconnect()

        if not isinstance(output, str) or not output.strip():
            logger.warning("mca-status returned no output for device %s", device.pk)
            return None

        values = parse_mca_status(output)
        if not values:
            return None

        def _as_int(field_name: str) -> int | None:
            raw = _first_present(values, _KEY_ALIASES[field_name])
            return int(float(raw)) if raw is not None else None

        def _as_float(field_name: str) -> float | None:
            raw = _first_present(values, _KEY_ALIASES[field_name])
            return float(raw) if raw is not None else None

        return CollectedReading(
            status="online",
            frequency_mhz=_as_int("frequency_mhz"),
            channel_width_mhz=_as_int("channel_width_mhz"),
            noise_floor_dbm=_as_int("noise_floor_dbm"),
            rssi_dbm=_as_int("rssi_dbm"),
            ccq_percent=_as_float("ccq_percent"),
            tx_rate_mbps=_as_float("tx_rate_mbps"),
            rx_rate_mbps=_as_float("rx_rate_mbps"),
            uptime_seconds=_as_int("uptime_seconds"),
            raw_payload=values,
        )
