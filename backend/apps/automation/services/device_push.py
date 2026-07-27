"""AirOS config push — the WEAKEST-CONFIDENCE code in this entire
platform, and deliberately flagged as such.

Reconfiguring a live radio is fundamentally different from reading its
status (Phase 2's SSH telemetry collector, `apps/telemetry/collectors/ssh.py`):
a wrong command here can take a real subscriber offline immediately, not
just produce a bad metric. `mca-config` is a real, documented AirOS
internal configuration tool on some Ubiquiti firmware versions
(`mca-config set <key> <value>` writes a config key, `mca-config apply`
commits it) — but the exact key names below, and whether `mca-config`
even exists, vary across the AirOS/AirMax firmware versions and device
families this platform supports (Rocket/NanoBeam/LiteBeam/PowerBeam/
airFiber). NOTHING here should be trusted beyond dry-run until confirmed
against a real device's actual CLI.

UNVERIFIED command keys (confirm via SSH on a real unit before trusting
beyond dry-run):
    radio1.channel   -> center frequency / channel
    radio1.power     -> TX power
    radio1.chwidth   -> channel width
"""

from __future__ import annotations

from django.conf import settings
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoBaseException
from paramiko.ssh_exception import SSHException

from apps.telemetry.collectors.ssh import parse_mca_status

# UNVERIFIED — see module docstring.
CONFIG_KEY_CHANNEL = "radio1.channel"
CONFIG_KEY_POWER = "radio1.power"
CONFIG_KEY_CHANNEL_WIDTH = "radio1.chwidth"

_FIELD_TO_CONFIG_KEY = {
    "center_frequency_mhz": CONFIG_KEY_CHANNEL,
    "tx_power_dbm": CONFIG_KEY_POWER,
    "channel_width_mhz": CONFIG_KEY_CHANNEL_WIDTH,
}


class DevicePushError(Exception):
    """Raised when a config push or post-change verification read fails —
    callers treat this as "the change could not be confirmed" and trigger
    rollback rather than assuming success.
    """


def build_commands(recommended_values: dict) -> list[str]:
    """Translate `recommended_values` (e.g. `{"tx_power_dbm": 28}`) into
    the UNVERIFIED AirOS CLI commands that would set them. Exposed
    separately from `push_config` so dry-run mode can log exactly what
    WOULD be sent without ever opening a connection.
    """
    commands = [
        f"mca-config set {_FIELD_TO_CONFIG_KEY[field]} {value}"
        for field, value in recommended_values.items()
        if field in _FIELD_TO_CONFIG_KEY
    ]
    if commands:
        commands.append("mca-config apply")
    return commands


def _connect(device, username, password, port, timeout) -> ConnectHandler:
    return ConnectHandler(
        device_type="linux",
        host=device.ip_address,
        username=username,
        password=password,
        port=port,
        conn_timeout=timeout,
        timeout=timeout,
    )


def push_config(
    device,
    recommended_values: dict,
    *,
    username: str | None = None,
    password: str | None = None,
    port: int | None = None,
    timeout: int | None = None,
) -> dict:
    """Connect to `device` and send the config commands for
    `recommended_values`. Raises `DevicePushError` on any failure. Never
    call this without a preceding dry-run and explicit operator awareness
    that this mechanism is unverified against real hardware.
    """
    if not device.ip_address:
        raise DevicePushError(f"Device {device.pk} has no ip_address — cannot push config.")

    commands = build_commands(recommended_values)
    if not commands:
        raise DevicePushError(f"No recognized config fields in {recommended_values!r} — nothing to push.")

    username = username or settings.SSH_DEFAULT_USERNAME
    password = password or settings.SSH_DEFAULT_PASSWORD
    port = port or settings.SSH_PORT
    timeout = timeout or settings.SSH_TIMEOUT_SECONDS

    if not username:
        raise DevicePushError("SSH_DEFAULT_USERNAME is not configured — cannot push config.")

    connection = None
    outputs = []
    try:
        connection = _connect(device, username, password, port, timeout)
        for command in commands:
            outputs.append(connection.send_command(command, read_timeout=timeout))
    except (NetmikoBaseException, SSHException, OSError) as exc:
        raise DevicePushError(f"SSH config push failed for device {device.pk} ({device.ip_address}): {exc}") from exc
    finally:
        if connection is not None:
            connection.disconnect()

    return {"commands_sent": commands, "device_outputs": outputs}


def read_current_radio_status(
    device,
    *,
    username: str | None = None,
    password: str | None = None,
    port: int | None = None,
    timeout: int | None = None,
) -> dict:
    """Read-only post-change verification via AirOS's `mca-status` — the
    same, reasonably-confident, read-only command Phase 2's SSH telemetry
    collector uses. Used to confirm a push actually took effect.
    """
    username = username or settings.SSH_DEFAULT_USERNAME
    password = password or settings.SSH_DEFAULT_PASSWORD
    port = port or settings.SSH_PORT
    timeout = timeout or settings.SSH_TIMEOUT_SECONDS

    connection = None
    try:
        connection = _connect(device, username, password, port, timeout)
        output = connection.send_command("mca-status", read_timeout=timeout)
    except (NetmikoBaseException, SSHException, OSError) as exc:
        raise DevicePushError(f"Post-change verification read failed for device {device.pk}: {exc}") from exc
    finally:
        if connection is not None:
            connection.disconnect()

    if not isinstance(output, str) or not output.strip():
        raise DevicePushError(f"mca-status returned no output for device {device.pk} during verification.")

    return parse_mca_status(output)
