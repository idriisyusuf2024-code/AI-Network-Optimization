from __future__ import annotations

import logging

from apps.devices.integrations.aircontrol.client import AirControlClient
from apps.devices.integrations.aircontrol.exceptions import AirControlError
from apps.telemetry.collectors.base import CollectedReading, TelemetryCollector
from apps.telemetry.models import TelemetrySource

logger = logging.getLogger(__name__)

# Best-effort field-name mapping from AirControl's device payload to our
# CollectedReading shape. AirControl's exact response shape is unconfirmed
# (see apps/devices/integrations/aircontrol/client.py) — adjust these once
# real API access lets you inspect an actual payload.
_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "frequency_mhz": ("frequency", "freq"),
    "channel_width_mhz": ("chanwidth", "channel_width"),
    "noise_floor_dbm": ("noisefloor", "noise_floor"),
    "rssi_dbm": ("rssi", "signal"),
    "snr_db": ("snr",),
    "ccq_percent": ("ccq",),
    "airmax_quality_percent": ("airmax_quality", "quality"),
    "airmax_capacity_percent": ("airmax_capacity", "capacity"),
    "tx_rate_mbps": ("tx_rate", "txrate"),
    "rx_rate_mbps": ("rx_rate", "rxrate"),
    "cpu_percent": ("cpu", "cpu_load"),
    "memory_percent": ("memory", "mem_load"),
    "temperature_celsius": ("temperature", "temp"),
    "connected_clients": ("clients", "stations", "num_stations"),
    "throughput_tx_mbps": ("throughput_tx", "tx_throughput"),
    "throughput_rx_mbps": ("throughput_rx", "rx_throughput"),
    "retransmission_percent": ("retransmissions", "retries"),
    "latency_ms": ("latency",),
    "packet_loss_percent": ("packet_loss", "loss"),
    "uptime_seconds": ("uptime",),
}


def _first_present(raw: dict, keys: tuple[str, ...]):
    for key in keys:
        if raw.get(key) is not None:
            return raw[key]
    return None


def _map_reading(raw: dict) -> CollectedReading:
    values = {field_name: _first_present(raw, aliases) for field_name, aliases in _FIELD_ALIASES.items()}

    signal_chains = raw.get("signal_chains") or raw.get("chains")
    firmware = raw.get("firmware") or raw.get("firmware_version") or ""
    status = "online" if raw.get("status") in ("online", "up", True) else "offline"

    return CollectedReading(
        external_device_id=str(raw.get("id") or raw.get("device_id") or "") or None,
        mac_address=(raw.get("mac") or raw.get("mac_address") or "").upper() or None,
        status=status,
        signal_chains=signal_chains if isinstance(signal_chains, list) else None,
        firmware_version=firmware,
        raw_payload=raw,
        **values,
    )


class AirControlTelemetryCollector(TelemetryCollector):
    """Primary telemetry source. AirControl's device-list view already
    renders live RSSI/CCQ/etc. for its own dashboard, so `collect_batch`
    fetches the whole fleet in a single `list_devices()` call rather than
    one request per device — the only way polling 11,000+ devices on a
    5-minute cadence is remotely feasible.
    """

    source = TelemetrySource.AIRCONTROL

    def __init__(self, client: AirControlClient | None = None):
        self._client = client

    def collect_batch(self, devices) -> dict[int, CollectedReading]:
        by_external_id = {d.external_aircontrol_id: d for d in devices if d.external_aircontrol_id}
        by_mac = {d.mac_address: d for d in devices if d.mac_address}
        if not by_external_id and not by_mac:
            return {}

        try:
            client = self._client or AirControlClient()
            with client:
                raw_devices = client.list_devices()
        except AirControlError as exc:
            logger.warning("AirControl telemetry collection failed: %s", exc)
            return {}

        results: dict[int, CollectedReading] = {}
        for raw in raw_devices:
            external_id = str(raw.get("id") or raw.get("device_id") or "")
            mac = (raw.get("mac") or raw.get("mac_address") or "").upper()
            device = by_external_id.get(external_id) or by_mac.get(mac)
            if device is None:
                continue
            results[device.pk] = _map_reading(raw)
        return results

    def collect(self, device) -> CollectedReading | None:
        return self.collect_batch([device]).get(device.pk)
