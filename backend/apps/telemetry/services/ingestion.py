from __future__ import annotations

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from apps.devices.models import Device, DeviceStatus
from apps.telemetry.collectors.base import CollectedReading
from apps.telemetry.models import TelemetryReading

logger = logging.getLogger(__name__)

_READING_FIELD_NAMES = [
    "frequency_mhz",
    "channel_width_mhz",
    "noise_floor_dbm",
    "rssi_dbm",
    "snr_db",
    "ccq_percent",
    "airmax_quality_percent",
    "airmax_capacity_percent",
    "tx_rate_mbps",
    "rx_rate_mbps",
    "cpu_percent",
    "memory_percent",
    "temperature_celsius",
    "connected_clients",
    "throughput_tx_mbps",
    "throughput_rx_mbps",
    "retransmission_percent",
    "latency_ms",
    "packet_loss_percent",
    "signal_chains",
    "uptime_seconds",
]

_STATUS_MAP = {"online": DeviceStatus.ONLINE, "offline": DeviceStatus.OFFLINE}


def record_reading(device: Device, reading: CollectedReading, source: str) -> TelemetryReading:
    """Persist a collected reading, refresh the device's inventory status,
    and push the update to any subscribed WebSocket clients.
    """
    now = timezone.now()

    field_values = {name: getattr(reading, name) for name in _READING_FIELD_NAMES}
    telemetry_reading = TelemetryReading.objects.create(
        device=device,
        collected_at=now,
        source=source,
        status=_STATUS_MAP.get(reading.status, DeviceStatus.UNKNOWN),
        firmware_version=reading.firmware_version,
        raw_payload=reading.raw_payload,
        **field_values,
    )

    device_updates = {"last_seen_at": now, "updated_at": now}
    new_status = _STATUS_MAP.get(reading.status)
    if new_status:
        device_updates["status"] = new_status
    if reading.firmware_version:
        device_updates["firmware_version"] = reading.firmware_version
    Device.objects.filter(pk=device.pk).update(**device_updates)

    _broadcast(telemetry_reading, device)
    return telemetry_reading


def _broadcast(reading: TelemetryReading, device: Device) -> None:
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    payload = {
        "type": "telemetry.reading",
        "device_id": device.pk,
        "sector_id": device.sector_id,
        "collected_at": reading.collected_at.isoformat(),
        "source": reading.source,
        "status": reading.status,
        "rssi_dbm": reading.rssi_dbm,
        "ccq_percent": reading.ccq_percent,
        "cpu_percent": reading.cpu_percent,
        "memory_percent": reading.memory_percent,
        "connected_clients": reading.connected_clients,
    }

    try:
        async_to_sync(channel_layer.group_send)(f"telemetry.device.{device.pk}", payload)
        if device.sector_id:
            async_to_sync(channel_layer.group_send)(f"telemetry.sector.{device.sector_id}", payload)
    except Exception:
        logger.exception("Failed to broadcast telemetry reading for device %s", device.pk)


def poll_device(device: Device, *, method: str | None = None) -> TelemetryReading | None:
    """On-demand single-device collection for devices AirControl doesn't
    cover. If `method` isn't given, tries SNMP first and falls back to
    SSH if SNMP returns no reading — a device might only have one
    protocol actually enabled, and trying both costs nothing extra for a
    one-off manual call. Returns `None` (never raises) if nothing
    answered, matching every collector's own honest-failure convention.
    """
    from apps.telemetry.collectors.snmp import SNMPTelemetryCollector
    from apps.telemetry.collectors.ssh import SSHTelemetryCollector

    collectors = []
    if method in (None, "snmp"):
        collectors.append(SNMPTelemetryCollector())
    if method in (None, "ssh"):
        collectors.append(SSHTelemetryCollector())

    for collector in collectors:
        reading = collector.collect(device)
        if reading is not None:
            return record_reading(device, reading, source=collector.source)
    return None


def collect_and_record_via_snmp_ssh(*, dry_run: bool = False) -> dict:
    """Scheduled bulk job, the SNMP/SSH counterpart to
    `collect_and_record_all_via_aircontrol`: every device with no
    AirControl identity but a real IP address — deliberately disjoint
    from the AirControl queryset so a device is never polled by both
    schedules at once.
    """
    from apps.telemetry.collectors.snmp import SNMPTelemetryCollector
    from apps.telemetry.collectors.ssh import SSHTelemetryCollector

    devices = list(
        Device.objects.filter(external_aircontrol_id="").exclude(ip_address=None).select_related("sector")
    )
    if not devices:
        return {"recorded": 0, "skipped": 0, "total": 0}

    snmp_collector = SNMPTelemetryCollector()
    ssh_collector = SSHTelemetryCollector()

    recorded = 0
    for device in devices:
        reading = snmp_collector.collect(device)
        collector = snmp_collector
        if reading is None:
            reading = ssh_collector.collect(device)
            collector = ssh_collector
        if reading is None:
            continue
        if not dry_run:
            record_reading(device, reading, source=collector.source)
        recorded += 1

    result = {"recorded": recorded, "skipped": len(devices) - recorded, "total": len(devices)}
    logger.info("Telemetry collection via SNMP/SSH complete: %s", result)
    return result


def collect_and_record_all_via_aircontrol(*, dry_run: bool = False) -> dict:
    """Main scheduled job: bulk-fetch metrics from AirControl for every
    device that has an AirControl identity, and record a reading for each
    one found in the response.
    """
    from apps.telemetry.collectors.aircontrol import AirControlTelemetryCollector

    devices = list(Device.objects.exclude(external_aircontrol_id=""))
    if not devices:
        return {"recorded": 0, "skipped": 0, "total": 0}

    collector = AirControlTelemetryCollector()
    readings_by_device_id = collector.collect_batch(devices)

    if dry_run:
        return {
            "recorded": len(readings_by_device_id),
            "skipped": len(devices) - len(readings_by_device_id),
            "total": len(devices),
        }

    devices_by_id = {device.pk: device for device in devices}
    recorded = 0
    for device_id, reading in readings_by_device_id.items():
        record_reading(devices_by_id[device_id], reading, source=collector.source)
        recorded += 1

    result = {"recorded": recorded, "skipped": len(devices) - recorded, "total": len(devices)}
    logger.info("Telemetry collection via AirControl complete: %s", result)
    return result
