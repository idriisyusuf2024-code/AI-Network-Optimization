"""DEV/DEMO ONLY.

Generates realistic-looking historical TelemetryReading data so every
analytics service in this app can be exercised end-to-end without a live
AirControl feed. Every row is tagged `source="synthetic"` so it's always
distinguishable from — and easy to purge separately from — real
telemetry. A handful of patterns are deliberately injected into specific
devices/sectors (interference, hidden-node, hardware risk, congestion) so
detection can be verified against a known target instead of guessed at.

Never run this against a production database.
"""

import random
from datetime import timedelta

import numpy as np
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.devices.models import Device, DeviceStatus
from apps.telemetry.models import TelemetryReading, TelemetrySource
from apps.telemetry.services.partitions import ensure_partitions_for_range


class Command(BaseCommand):
    help = (
        "DEV/DEMO ONLY: backfill synthetic telemetry history (tagged source='synthetic') "
        "so the analytics services can be exercised end-to-end. Never run against production."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14, help="How many days of history to generate.")
        parser.add_argument("--interval-hours", type=float, default=1.0, help="Hours between readings.")
        parser.add_argument("--clear", action="store_true", help="Delete existing synthetic readings first.")
        parser.add_argument("--seed", type=int, default=42, help="Random seed, for reproducible demos.")

    def handle(self, *args, **options):
        if options["clear"]:
            deleted, _ = TelemetryReading.objects.filter(source=TelemetrySource.SYNTHETIC).delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} prior synthetic telemetry rows."))

        devices = list(Device.objects.select_related("sector").all())
        if not devices:
            self.stdout.write(self.style.WARNING("No devices exist — nothing to generate telemetry for."))
            return

        days = options["days"]
        interval_hours = options["interval_hours"]
        now = timezone.now()
        start = now - timedelta(days=days)

        ensure_partitions_for_range(start.date(), now.date())

        rng = random.Random(options["seed"])
        np_rng = np.random.default_rng(options["seed"])

        step_count = int(days * 24 / interval_hours)
        timestamps = [start + timedelta(hours=i * interval_hours) for i in range(step_count)]
        last_index = max(step_count - 1, 1)

        # Deliberately injected patterns, pinned to specific devices/a
        # sector so detection can be checked against a known target.
        interference_device = devices[0]
        hidden_node_device = devices[1] if len(devices) > 1 else devices[0]
        hardware_risk_device = devices[2] if len(devices) > 2 else devices[0]
        congestion_sector = interference_device.sector

        self.stdout.write(
            "Injecting patterns — "
            f"interference: device {interference_device.pk} ({interference_device.name}); "
            f"hidden-node: device {hidden_node_device.pk} ({hidden_node_device.name}); "
            f"hardware-risk: device {hardware_risk_device.pk} ({hardware_risk_device.name}); "
            f"congestion: sector {congestion_sector.pk if congestion_sector else 'n/a (no sector)'}"
        )

        readings = []
        for device in devices:
            base_rssi = rng.uniform(-65, -50)
            base_ccq = rng.uniform(90, 99)
            base_noise_floor = rng.uniform(-98, -92)
            base_cpu = rng.uniform(10, 30)
            base_temp = rng.uniform(35, 45)
            uptime_seconds = rng.randint(3600, 30 * 86400)

            for i, collected_at in enumerate(timestamps):
                progress = i / last_index
                # Daily usage curve: trough overnight, peak in the evening.
                daily_factor = 0.5 + 0.5 * np.sin((collected_at.hour - 8) / 24 * 2 * np.pi)

                rssi = base_rssi + np_rng.normal(0, 1.5)
                ccq = float(np.clip(base_ccq + np_rng.normal(0, 1.5), 0, 100))
                noise_floor = base_noise_floor + np_rng.normal(0, 1)
                cpu = float(np.clip(base_cpu + daily_factor * 10 + np_rng.normal(0, 3), 1, 95))
                temperature = base_temp + daily_factor * 3 + np_rng.normal(0, 1)
                connected_clients = max(0, int(5 + daily_factor * 15 + np_rng.normal(0, 1)))
                retransmission = max(0.0, float(np_rng.normal(3, 1.5)))
                packet_loss = max(0.0, float(np_rng.normal(0.5, 0.3)))
                latency = max(1.0, float(np_rng.normal(15, 4)))
                throughput_tx = max(0.0, daily_factor * 8 + np_rng.normal(0, 1))
                throughput_rx = max(0.0, daily_factor * 15 + np_rng.normal(0, 2))
                uptime_seconds += int(interval_hours * 3600)

                if device.pk == interference_device.pk:
                    # Rising noise floor + dropping CCQ while RSSI holds steady.
                    noise_floor = base_noise_floor + progress * 15 + np_rng.normal(0, 0.5)
                    ccq = float(np.clip(base_ccq - progress * 35 + np_rng.normal(0, 1), 0, 100))
                    rssi = base_rssi + np_rng.normal(0, 0.5)

                if device.pk == hidden_node_device.pk:
                    # Elevated retransmissions despite a strong link.
                    retransmission = rng.uniform(18, 28)
                    rssi = rng.uniform(-60, -50)
                    ccq = rng.uniform(88, 97)

                if device.pk == hardware_risk_device.pk:
                    # Rising CPU/temperature plus a couple of reboots.
                    cpu = float(np.clip(base_cpu + progress * 60 + np_rng.normal(0, 2), 1, 99))
                    temperature = base_temp + progress * 25 + np_rng.normal(0, 1)
                    if i in (step_count // 3, 2 * step_count // 3):
                        uptime_seconds = rng.randint(60, 600)

                if congestion_sector and device.sector_id == congestion_sector.pk:
                    # Fleet-wide rising load across this sector.
                    connected_clients = int(connected_clients + progress * 40)

                readings.append(
                    TelemetryReading(
                        device=device,
                        collected_at=collected_at,
                        source=TelemetrySource.SYNTHETIC,
                        status=DeviceStatus.ONLINE,
                        frequency_mhz=5500,
                        channel_width_mhz=40,
                        noise_floor_dbm=round(noise_floor),
                        rssi_dbm=round(rssi),
                        snr_db=round(rssi - noise_floor, 1),
                        ccq_percent=round(ccq, 1),
                        cpu_percent=round(cpu, 1),
                        memory_percent=round(float(np.clip(base_cpu + 20, 5, 95)), 1),
                        temperature_celsius=round(temperature, 1),
                        connected_clients=connected_clients,
                        throughput_tx_mbps=round(throughput_tx, 2),
                        throughput_rx_mbps=round(throughput_rx, 2),
                        retransmission_percent=round(retransmission, 1),
                        latency_ms=round(latency, 1),
                        packet_loss_percent=round(packet_loss, 2),
                        uptime_seconds=uptime_seconds,
                        firmware_version=device.firmware_version or "8.7.11",
                    )
                )

        with transaction.atomic():
            TelemetryReading.objects.bulk_create(readings, batch_size=1000)

        self.stdout.write(
            self.style.SUCCESS(
                f"Generated {len(readings)} synthetic telemetry readings across {len(devices)} "
                f"device(s) ({days} days, every {interval_hours}h)."
            )
        )
