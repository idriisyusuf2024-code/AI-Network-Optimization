from django.db import models

from apps.devices.models import DeviceStatus


class TelemetrySource(models.TextChoices):
    AIRCONTROL = "aircontrol", "AirControl"
    SNMP = "snmp", "SNMP"
    SSH = "ssh", "SSH"
    SYNTHETIC = "synthetic", "Synthetic (dev/demo)"


class TelemetryReading(models.Model):
    """One point-in-time snapshot of a device's operating metrics.

    Stored in a PostgreSQL table range-partitioned by `collected_at`
    (monthly) — see migrations/0001_initial.py, which is hand-written
    (`SeparateDatabaseAndState`) since Django's migration framework has no
    native support for declarative partitioning. Because of that, **any
    future schema change to this model must also be a hand-written
    migration** to keep the real partitioned DDL in sync with what
    Django's migration state believes exists — a plain `makemigrations`
    diff for this model is not safe to apply as-is.
    """

    device = models.ForeignKey(
        "devices.Device",
        on_delete=models.CASCADE,
        related_name="telemetry_readings",
        db_index=False,  # covered by the composite (device, -collected_at) index below
    )
    collected_at = models.DateTimeField(help_text="When this reading was taken (partition key).")
    source = models.CharField(max_length=16, choices=TelemetrySource.choices)
    status = models.CharField(max_length=20, choices=DeviceStatus.choices, default=DeviceStatus.UNKNOWN)

    frequency_mhz = models.PositiveIntegerField(null=True, blank=True)
    channel_width_mhz = models.PositiveIntegerField(null=True, blank=True)
    noise_floor_dbm = models.SmallIntegerField(null=True, blank=True)
    rssi_dbm = models.SmallIntegerField(null=True, blank=True)
    snr_db = models.FloatField(null=True, blank=True)
    ccq_percent = models.FloatField(null=True, blank=True)
    airmax_quality_percent = models.FloatField(null=True, blank=True)
    airmax_capacity_percent = models.FloatField(null=True, blank=True)
    tx_rate_mbps = models.FloatField(null=True, blank=True)
    rx_rate_mbps = models.FloatField(null=True, blank=True)
    cpu_percent = models.FloatField(null=True, blank=True)
    memory_percent = models.FloatField(null=True, blank=True)
    temperature_celsius = models.FloatField(null=True, blank=True)
    connected_clients = models.PositiveIntegerField(null=True, blank=True)
    throughput_tx_mbps = models.FloatField(null=True, blank=True)
    throughput_rx_mbps = models.FloatField(null=True, blank=True)
    retransmission_percent = models.FloatField(null=True, blank=True)
    latency_ms = models.FloatField(null=True, blank=True)
    packet_loss_percent = models.FloatField(null=True, blank=True)
    signal_chains = models.JSONField(
        null=True, blank=True, help_text="Per-chain RSSI in dBm, e.g. [-58, -61]"
    )
    uptime_seconds = models.BigIntegerField(null=True, blank=True)
    firmware_version = models.CharField(max_length=64, blank=True)
    raw_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-collected_at"]
        indexes = [
            models.Index(fields=["device", "-collected_at"], name="telemetry_device_time_idx"),
        ]

    def __str__(self):
        return f"device {self.device_id} @ {self.collected_at:%Y-%m-%d %H:%M:%S}"
