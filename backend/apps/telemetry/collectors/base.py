from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CollectedReading:
    """Normalized telemetry data any collector produces, ready to hand to
    `telemetry.services.ingestion.record_reading`. Every metric is
    optional since no single source/device reports all of them.
    """

    external_device_id: str | None = None
    mac_address: str | None = None
    status: str = "unknown"
    frequency_mhz: int | None = None
    channel_width_mhz: int | None = None
    noise_floor_dbm: int | None = None
    rssi_dbm: int | None = None
    snr_db: float | None = None
    ccq_percent: float | None = None
    airmax_quality_percent: float | None = None
    airmax_capacity_percent: float | None = None
    tx_rate_mbps: float | None = None
    rx_rate_mbps: float | None = None
    cpu_percent: float | None = None
    memory_percent: float | None = None
    temperature_celsius: float | None = None
    connected_clients: int | None = None
    throughput_tx_mbps: float | None = None
    throughput_rx_mbps: float | None = None
    retransmission_percent: float | None = None
    latency_ms: float | None = None
    packet_loss_percent: float | None = None
    signal_chains: list[int] | None = None
    uptime_seconds: int | None = None
    firmware_version: str = ""
    raw_payload: dict[str, Any] = field(default_factory=dict)


class TelemetryCollector(abc.ABC):
    """Strategy interface: fetch metrics for a device from one particular
    source. Concrete strategies map wildly different wire formats
    (AirControl JSON, SNMP OIDs, AirOS `mca-status` text) onto the same
    `CollectedReading` shape so the ingestion service never needs to know
    which source a reading came from.
    """

    source: str  # matches telemetry.models.TelemetrySource

    def collect_batch(self, devices) -> dict[int, CollectedReading]:
        """Default: collect one device at a time. Override when a source
        can fetch everything in a single bulk call (AirControl's device
        list covers the whole fleet in one request).
        """
        results: dict[int, CollectedReading] = {}
        for device in devices:
            reading = self.collect(device)
            if reading is not None:
                results[device.pk] = reading
        return results

    @abc.abstractmethod
    def collect(self, device) -> CollectedReading | None:
        """Collect one reading for a single `devices.Device`. Returns None
        if the device isn't reachable/covered by this collector.
        """
        raise NotImplementedError
