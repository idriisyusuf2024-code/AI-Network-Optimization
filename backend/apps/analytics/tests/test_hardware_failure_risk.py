import pandas as pd
import pytest
from django.utils import timezone

from apps.analytics.models import AIPrediction
from apps.analytics.services.hardware_failure_risk import compute_for_device, compute_hardware_risk
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _frame(n_days, cpu_fn, temp_fn, uptime_fn):
    base = pd.Timestamp("2026-01-01", tz="UTC")
    return pd.DataFrame(
        [
            {
                "collected_at": base + pd.Timedelta(days=i),
                "cpu_percent": cpu_fn(i),
                "temperature_celsius": temp_fn(i),
                "uptime_seconds": uptime_fn(i),
            }
            for i in range(n_days)
        ]
    )


def test_stable_device_has_low_risk():
    frame = _frame(10, lambda i: 20, lambda i: 40, lambda i: 1000 + i * 86400)
    as_of = frame["collected_at"].iloc[-1].to_pydatetime()

    result = compute_hardware_risk(frame, as_of=as_of)

    assert result.risk_level == "low"
    assert result.risk_score < 25


def test_rising_cpu_and_temperature_with_reboots_is_critical():
    def cpu(i):
        return 20 + i * 6

    def temp(i):
        return 35 + i * 2

    def uptime(i):
        return 100 if i == 5 else 1000 + i * 86400

    frame = _frame(10, cpu, temp, uptime)
    as_of = frame["collected_at"].iloc[-1].to_pydatetime()

    result = compute_hardware_risk(frame, as_of=as_of)

    assert result.risk_level in ("high", "critical")
    assert result.factors["cpu_trend"] > 0
    assert result.factors["temperature_trend"] > 0
    assert result.factors["reboot_frequency"] > 0


def test_large_last_seen_gap_increases_risk():
    frame = _frame(5, lambda i: 20, lambda i: 40, lambda i: 1000 + i * 86400)
    far_future = frame["collected_at"].iloc[-1].to_pydatetime() + timezone.timedelta(days=10)

    result = compute_hardware_risk(frame, as_of=far_future)

    assert result.factors["last_seen_gap"] > 0


def test_compute_for_device_persists_prediction():
    device = DeviceFactory()
    for i in range(8):
        TelemetryReadingFactory(
            device=device,
            collected_at=timezone.now() - timezone.timedelta(days=8 - i),
            cpu_percent=20,
            temperature_celsius=40,
        )

    prediction = compute_for_device(device, min_samples=6)

    assert AIPrediction.objects.filter(pk=prediction.pk, prediction_type="hardware_failure").exists()
    assert prediction.model_version == "heuristic-v1"
