"""Shared data-access layer every analytics service is built on: pulls
recent `TelemetryReading` history into a pandas DataFrame. Kept
deliberately dumb (fetch + shape only) — feature engineering/aggregation
specific to one service (e.g. sector-level time-bucketing for congestion
forecasting) lives in that service, not here.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from django.utils import timezone

from apps.telemetry.models import TelemetryReading

DEFAULT_LOOKBACK_DAYS = 14
DEFAULT_MIN_SAMPLES = 5

_DEVICE_FEATURE_COLUMNS = [
    "collected_at",
    "rssi_dbm",
    "snr_db",
    "ccq_percent",
    "noise_floor_dbm",
    "cpu_percent",
    "memory_percent",
    "temperature_celsius",
    "connected_clients",
    "throughput_tx_mbps",
    "throughput_rx_mbps",
    "retransmission_percent",
    "latency_ms",
    "packet_loss_percent",
    "uptime_seconds",
    "status",
]


class InsufficientDataError(Exception):
    """Raised when there isn't enough historical data to produce a
    meaningful result. Callers should catch this and skip the
    device/sector rather than persisting a misleadingly confident result
    computed from almost nothing.
    """

    def __init__(self, available: int, required: int):
        self.available = available
        self.required = required
        super().__init__(f"only {available} samples available, need at least {required}")


def device_telemetry_frame(
    device, *, lookback_days: int = DEFAULT_LOOKBACK_DAYS, min_samples: int = DEFAULT_MIN_SAMPLES
) -> pd.DataFrame:
    """Recent TelemetryReading history for one device, oldest first."""
    since = timezone.now() - timezone.timedelta(days=lookback_days)
    queryset = (
        TelemetryReading.objects.filter(device=device, collected_at__gte=since)
        .order_by("collected_at")
        .values(*_DEVICE_FEATURE_COLUMNS)
    )
    frame = pd.DataFrame.from_records(list(queryset))

    if len(frame) < min_samples:
        raise InsufficientDataError(available=len(frame), required=min_samples)

    return frame


def trend_slope(frame: pd.DataFrame, column: str) -> float | None:
    """Linear trend slope of `column` in units/day over an oldest-first
    frame with a `collected_at` column, or None if there isn't enough
    valid data to fit a meaningful line. Shared by every service that
    needs "is this rising/falling" (interference detection, hardware
    failure risk).

    Per-day, not per-hour: RF/hardware degradation this is meant to catch
    realistically unfolds over days-to-weeks, not hours — a per-hour slope
    of a multi-day trend rounds down to something indistinguishable from
    noise.
    """
    if column not in frame:
        return None
    series = frame[column]
    valid = series.notna()
    if valid.sum() < 3:
        return None

    elapsed_days = (
        frame.loc[valid, "collected_at"] - frame.loc[valid, "collected_at"].iloc[0]
    ).dt.total_seconds() / 86400.0
    if elapsed_days.nunique() < 2:
        return None

    slope, _intercept = np.polyfit(elapsed_days, series.loc[valid].astype(float), 1)
    return float(slope)


def count_reboots(uptime_series: pd.Series) -> int:
    """A drop in uptime_seconds between consecutive readings means the
    device rebooted in between. Shared by health scoring and hardware
    failure risk.
    """
    series = uptime_series.dropna()
    if len(series) < 2:
        return 0
    return int((series.diff().dropna() < 0).sum())


def sector_utilization_frame(
    sector, *, lookback_days: int = DEFAULT_LOOKBACK_DAYS, min_samples: int = DEFAULT_MIN_SAMPLES
) -> pd.DataFrame:
    """Recent per-reading connected_clients/throughput across every device
    in a sector, oldest first. One row per device reading (not yet
    aggregated by time bucket) — congestion/trend/capacity forecasting
    does its own resampling since the right bucket size differs by use.
    """
    since = timezone.now() - timezone.timedelta(days=lookback_days)
    queryset = (
        TelemetryReading.objects.filter(device__sector=sector, collected_at__gte=since)
        .order_by("collected_at")
        .values("collected_at", "connected_clients", "throughput_tx_mbps", "throughput_rx_mbps")
    )
    frame = pd.DataFrame.from_records(list(queryset))

    if len(frame) < min_samples:
        raise InsufficientDataError(available=len(frame), required=min_samples)

    return frame
