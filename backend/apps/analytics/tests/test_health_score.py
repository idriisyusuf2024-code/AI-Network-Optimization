import pandas as pd
import pytest

from apps.analytics.models import HealthScore
from apps.analytics.services.health_score import compute_for_device, compute_health_score
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _frame(rows):
    return pd.DataFrame(
        [
            {"collected_at": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(hours=i), **row}
            for i, row in enumerate(rows)
        ]
    )


def test_healthy_device_scores_high():
    rows = [{"rssi_dbm": -55, "ccq_percent": 98, "packet_loss_percent": 0.1, "retransmission_percent": 1, "uptime_seconds": 1000 + i * 3600, "cpu_percent": 10, "memory_percent": 20} for i in range(10)]
    frame = _frame(rows)

    result = compute_health_score(frame)

    assert result.score > 85
    assert result.confidence > 0


def test_degraded_device_scores_low():
    rows = [{"rssi_dbm": -92, "ccq_percent": 15, "packet_loss_percent": 15, "retransmission_percent": 25, "uptime_seconds": 1000 + i * 3600, "cpu_percent": 90, "memory_percent": 88} for i in range(10)]
    frame = _frame(rows)

    result = compute_health_score(frame)

    assert result.score < 40


def test_reboots_reduce_uptime_stability_factor():
    rows = [{"rssi_dbm": -55, "uptime_seconds": 1000 + i * 3600} for i in range(5)]
    rows[3]["uptime_seconds"] = 100  # simulated reboot
    frame = _frame(rows)

    result = compute_health_score(frame)

    assert result.factors["uptime_stability"] < 100


def test_confidence_scales_with_sample_count_and_completeness():
    sparse_frame = _frame([{"rssi_dbm": -55}])
    rich_frame = _frame(
        [{"rssi_dbm": -55, "ccq_percent": 95, "packet_loss_percent": 0.5, "retransmission_percent": 2, "uptime_seconds": 1000 + i * 3600, "cpu_percent": 15, "memory_percent": 25} for i in range(25)]
    )

    sparse_result = compute_health_score(sparse_frame)
    rich_result = compute_health_score(rich_frame)

    assert rich_result.confidence > sparse_result.confidence


def test_compute_for_device_persists_health_score():
    device = DeviceFactory()
    for _ in range(6):
        TelemetryReadingFactory(device=device, rssi_dbm=-55, ccq_percent=95)

    health_score = compute_for_device(device, min_samples=5)

    assert HealthScore.objects.filter(pk=health_score.pk, device=device).exists()
