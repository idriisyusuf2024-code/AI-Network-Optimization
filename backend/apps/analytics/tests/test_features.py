import pandas as pd
import pytest

from apps.analytics.services.features import (
    InsufficientDataError,
    count_reboots,
    device_telemetry_frame,
    sector_utilization_frame,
    trend_slope,
)
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def test_device_telemetry_frame_raises_when_insufficient():
    device = DeviceFactory()
    with pytest.raises(InsufficientDataError) as exc_info:
        device_telemetry_frame(device, min_samples=5)
    assert exc_info.value.available == 0
    assert exc_info.value.required == 5


def test_device_telemetry_frame_returns_data_when_sufficient():
    device = DeviceFactory()
    for _ in range(3):
        TelemetryReadingFactory(device=device)

    frame = device_telemetry_frame(device, min_samples=3)

    assert len(frame) == 3
    assert list(frame["collected_at"]) == sorted(frame["collected_at"])


def test_sector_utilization_frame_raises_when_insufficient():
    device = DeviceFactory()
    with pytest.raises(InsufficientDataError):
        sector_utilization_frame(device.sector, min_samples=5)


def test_trend_slope_returns_none_for_missing_column():
    frame = pd.DataFrame([{"collected_at": pd.Timestamp.now(tz="UTC")}])
    assert trend_slope(frame, "cpu_percent") is None


def test_trend_slope_returns_none_with_too_few_points():
    frame = pd.DataFrame(
        [
            {"collected_at": pd.Timestamp("2026-01-01", tz="UTC"), "cpu_percent": 10},
            {"collected_at": pd.Timestamp("2026-01-02", tz="UTC"), "cpu_percent": 12},
        ]
    )
    assert trend_slope(frame, "cpu_percent") is None


def test_trend_slope_computes_rise_per_day():
    rows = [
        {"collected_at": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(days=i), "cpu_percent": 10 + i * 2}
        for i in range(5)
    ]
    frame = pd.DataFrame(rows)

    slope = trend_slope(frame, "cpu_percent")

    assert slope == pytest.approx(2.0, abs=0.01)


def test_count_reboots_detects_uptime_drop():
    series = pd.Series([100, 200, 300, 50, 150, 250])
    assert count_reboots(series) == 1


def test_count_reboots_zero_when_monotonic():
    series = pd.Series([100, 200, 300, 400])
    assert count_reboots(series) == 0
