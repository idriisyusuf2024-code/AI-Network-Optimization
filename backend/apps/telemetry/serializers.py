from rest_framework import serializers

from apps.telemetry.models import TelemetryReading


class TelemetryReadingSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = TelemetryReading
        fields = [
            "id",
            "device",
            "device_name",
            "collected_at",
            "source",
            "status",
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
            "firmware_version",
        ]
        read_only_fields = fields
