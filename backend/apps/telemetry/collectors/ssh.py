from __future__ import annotations

import logging
import re

from django.conf import settings
from django.utils import timezone
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoBaseException
from paramiko.ssh_exception import SSHException

from apps.telemetry.collectors.base import CollectedReading, TelemetryCollector
from apps.telemetry.models import TelemetryReading, TelemetrySource

logger = logging.getLogger(__name__)

# AirOS's `mca-status` CLI command prints parseable `key=value` lines — a
# well-known technique among open-source Ubiquiti/AirMax monitoring tools.
# The primary key names below are CONFIRMED against a real unit (Rocket
# Prism 5AC Gen2, firmware XC.qca955x.v8.7.17) — flat camelCase, not the
# originally-guessed dotted `wlan.*`/`wireless.*` style. That guessed style
# is kept as a fallback in case older AirOS (M-series/XM firmware) uses it
# instead, but it's speculative, never itself confirmed against hardware.
#
# Notably, this firmware family reports no CCQ field at all under any of
# these aliases — it uses EVM/CINR instead — so `ccq_percent` naturally
# comes out None for it rather than being mapped to something that isn't
# really CCQ. Left alias-based (not hardcoded None) since other firmware
# in the fleet may genuinely report CCQ under one of these names.
_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "frequency_mhz": ("centerFreq", "freq", "wlan.freq", "wireless.frequency"),
    "channel_width_mhz": ("chanbw", "wlan.chanbw", "wireless.chanbw"),
    "noise_floor_dbm": ("noise", "wlan.noisef", "wireless.noisef"),
    "rssi_dbm": ("signal", "wlan.signal", "wireless.rssi"),
    "ccq_percent": ("ccq", "wlan.ccq", "wireless.ccq"),
    "snr_db": ("cinr", "snr"),
    "tx_rate_mbps": ("wlanTxRate", "wlan.txrate", "wireless.txrate"),
    "rx_rate_mbps": ("wlanRxRate", "wlan.rxrate", "wireless.rxrate"),
    "cpu_percent": ("cpuUsage",),
    "connected_clients": ("wlanConnections",),
    "uptime_seconds": ("uptime", "host.uptime", "sys.uptime"),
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


def _memory_percent(values: dict) -> float | None:
    """`mca-status` reports `memTotal`/`memFree` in KB, not a ready-made
    percentage — derive it the same way `free`/`top` would.
    """
    try:
        total = float(values["memTotal"])
        free = float(values["memFree"])
    except (KeyError, ValueError):
        return None
    if total <= 0:
        return None
    return round((total - free) / total * 100, 1)


def _throughput_mbps(device, values: dict) -> tuple[float | None, float | None]:
    """Real upload/download throughput needs a rate, but `mca-status` only
    reports cumulative interface byte counters (`wlanRxBytes`/`wlanTxBytes`,
    total since boot) — so this derives Mbps from the delta against the
    device's own previous SSH reading, the same way any bandwidth monitor
    (e.g. `vnstat`) computes a rate from counters.

    Direction is from the AP's own interface perspective, matching this
    file's existing `rx_rate_mbps`/`tx_rate_mbps` convention: `wlanRxBytes`
    is what the AP *received* over the air — i.e. subscriber upload — and
    `wlanTxBytes` is what it *transmitted* — subscriber download.

    Returns (None, None) on a device's first-ever poll (no baseline yet),
    or if the counters went backwards (the device rebooted since the last
    poll, resetting them) — a wrong number is worse than none here.
    """
    try:
        rx_bytes = int(values["wlanRxBytes"])
        tx_bytes = int(values["wlanTxBytes"])
    except (KeyError, ValueError):
        return None, None

    previous = TelemetryReading.objects.filter(device=device, source=TelemetrySource.SSH).order_by(
        "-collected_at"
    ).first()
    if previous is None:
        return None, None

    elapsed_seconds = (timezone.now() - previous.collected_at).total_seconds()
    if elapsed_seconds <= 0:
        return None, None

    try:
        prev_rx_bytes = int(previous.raw_payload["wlanRxBytes"])
        prev_tx_bytes = int(previous.raw_payload["wlanTxBytes"])
    except (KeyError, ValueError, TypeError):
        return None, None

    delta_rx_bytes = rx_bytes - prev_rx_bytes
    delta_tx_bytes = tx_bytes - prev_tx_bytes
    if delta_rx_bytes < 0 or delta_tx_bytes < 0:
        return None, None

    rx_mbps = round((delta_rx_bytes * 8) / elapsed_seconds / 1_000_000, 2)
    tx_mbps = round((delta_tx_bytes * 8) / elapsed_seconds / 1_000_000, 2)
    return rx_mbps, tx_mbps


def _signal_chains(values: dict) -> list[int] | None:
    """Dual/multi-chain per-antenna RSSI: `chain0Signal`, `chain1Signal`, ...
    Confirmed present (2 chains) on a real Rocket Prism 5AC Gen2.
    """
    chains = []
    index = 0
    while f"chain{index}Signal" in values:
        try:
            chains.append(int(float(values[f"chain{index}Signal"])))
        except ValueError:
            break
        index += 1
    return chains or None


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
        self._default_username = username or settings.SSH_DEFAULT_USERNAME
        self._default_password = password or settings.SSH_DEFAULT_PASSWORD
        self.port = port or settings.SSH_PORT
        self.timeout = timeout or settings.SSH_TIMEOUT_SECONDS

    def _credentials_for(self, device) -> tuple[str, str]:
        """A sector with its own `ssh_username`/`ssh_password`
        (`Sector` model, encrypted at rest) overrides the fleet-wide
        default for every device on it — some sites use a different SSH
        password than the rest of the fleet. Each field falls back to
        the global default independently, so a sector can override just
        the password (same username everywhere) without also having to
        repeat the username.
        """
        sector = getattr(device, "sector", None)
        username = (sector.ssh_username if sector else "") or self._default_username
        password = (sector.ssh_password if sector else "") or self._default_password
        return username, password

    def collect(self, device) -> CollectedReading | None:
        username, password = self._credentials_for(device)
        if not device.ip_address or not username:
            return None

        connection = None
        try:
            connection = ConnectHandler(
                device_type="linux",
                host=device.ip_address,
                username=username,
                password=password,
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

        rx_throughput_mbps, tx_throughput_mbps = _throughput_mbps(device, values)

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
            snr_db=_as_float("snr_db"),
            ccq_percent=_as_float("ccq_percent"),
            tx_rate_mbps=_as_float("tx_rate_mbps"),
            rx_rate_mbps=_as_float("rx_rate_mbps"),
            cpu_percent=_as_float("cpu_percent"),
            memory_percent=_memory_percent(values),
            connected_clients=_as_int("connected_clients"),
            signal_chains=_signal_chains(values),
            uptime_seconds=_as_int("uptime_seconds"),
            throughput_rx_mbps=rx_throughput_mbps,  # AP-received = subscriber upload
            throughput_tx_mbps=tx_throughput_mbps,  # AP-transmitted = subscriber download
            raw_payload=values,
        )
