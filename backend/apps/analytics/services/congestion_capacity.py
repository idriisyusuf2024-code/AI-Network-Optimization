"""Congestion Prediction + Trend Analysis + Capacity Forecasting — these
three spec capabilities are genuinely the same underlying computation (a
linear trend fit over a sector's historical connected-client load), just
read at different horizons, so one regression powers three named public
functions instead of three near-duplicate services.

Trend fit uses per-day units throughout: sector-level load growth
realistically unfolds over days-to-weeks, and a per-hour slope of a
multi-day trend rounds down to something indistinguishable from noise.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from apps.analytics.models import AIPrediction, PredictionType
from apps.analytics.services.features import InsufficientDataError, sector_utilization_frame

MODEL_VERSION = "linreg-v1"
MIN_HOURLY_BUCKETS_FOR_TREND = 6
TREND_DIRECTION_THRESHOLD = 0.3  # clients/day; |slope| must clear this to call it rising/falling


@dataclass
class TrendFit:
    slope_clients_per_day: float
    direction: str  # "rising" | "falling" | "stable"
    r_squared: float
    confidence: float
    sample_hours: int


def _bucket_hourly(frame: pd.DataFrame) -> pd.DataFrame:
    """Sum connected_clients/throughput across every device reading in the
    sector per hour. Hours with zero readings are dropped rather than
    filled with 0 — a gap in polling isn't the same as zero load.
    """
    indexed = frame.set_index("collected_at")[["connected_clients", "throughput_tx_mbps", "throughput_rx_mbps"]]
    counts = indexed["connected_clients"].resample("1h").count()
    bucketed = indexed.resample("1h").sum()
    return bucketed[counts > 0]


def _fit_utilization_trend(sector, **frame_kwargs) -> tuple[pd.DataFrame, LinearRegression, TrendFit]:
    """Raises InsufficientDataError (same as every other service in this
    app) whenever there isn't enough data to fit a meaningful trend —
    whether that's too few raw readings, or enough raw readings that
    don't cover enough distinct hourly buckets.
    """
    frame = sector_utilization_frame(sector, **frame_kwargs)
    bucketed = _bucket_hourly(frame)
    if len(bucketed) < MIN_HOURLY_BUCKETS_FOR_TREND:
        raise InsufficientDataError(available=len(bucketed), required=MIN_HOURLY_BUCKETS_FOR_TREND)

    elapsed_days = (bucketed.index - bucketed.index[0]).total_seconds() / 86400.0
    x = elapsed_days.to_numpy().reshape(-1, 1)
    y = bucketed["connected_clients"].to_numpy()

    model = LinearRegression().fit(x, y)
    r_squared = float(model.score(x, y))
    slope = float(model.coef_[0])
    direction = (
        "rising"
        if slope > TREND_DIRECTION_THRESHOLD
        else "falling"
        if slope < -TREND_DIRECTION_THRESHOLD
        else "stable"
    )
    confidence = float(np.clip(r_squared, 0, 1)) * min(1.0, len(bucketed) / MIN_HOURLY_BUCKETS_FOR_TREND)

    trend = TrendFit(
        slope_clients_per_day=round(slope, 3),
        direction=direction,
        r_squared=round(r_squared, 3),
        confidence=round(confidence, 3),
        sample_hours=len(bucketed),
    )
    return bucketed, model, trend


def analyze_trend(sector, **frame_kwargs) -> AIPrediction:
    """Trend Analysis — is this sector's load rising, falling, or stable,
    and how strongly (R²) does the linear fit explain the data. Raises
    InsufficientDataError if there isn't enough history yet.
    """
    _bucketed, _model, trend = _fit_utilization_trend(sector, **frame_kwargs)

    return AIPrediction.objects.create(
        sector=sector,
        prediction_type=PredictionType.TREND,
        predicted_value=trend.slope_clients_per_day,
        confidence_score=trend.confidence,
        model_version=MODEL_VERSION,
        details={
            "direction": trend.direction,
            "r_squared": trend.r_squared,
            "sample_hours": trend.sample_hours,
        },
    )


def predict_congestion(sector, *, horizon_hours: int = 24, **frame_kwargs) -> AIPrediction:
    """Congestion Prediction — extrapolated connected-client load at
    `horizon_hours` from now, along with the trend driving it. Raises
    InsufficientDataError if there isn't enough history yet.
    """
    bucketed, model, trend = _fit_utilization_trend(sector, **frame_kwargs)

    last_x_days = (bucketed.index[-1] - bucketed.index[0]).total_seconds() / 86400.0
    predicted_clients = float(model.predict([[last_x_days + horizon_hours / 24.0]])[0])

    return AIPrediction.objects.create(
        sector=sector,
        prediction_type=PredictionType.CONGESTION,
        predicted_value=round(max(predicted_clients, 0), 1),
        confidence_score=trend.confidence,
        horizon=f"{horizon_hours}h",
        model_version=MODEL_VERSION,
        details={
            "trend_direction": trend.direction,
            "r_squared": trend.r_squared,
            "current_avg_clients": round(float(bucketed["connected_clients"].tail(3).mean()), 1),
        },
    )


def forecast_capacity(sector, *, capacity_ceiling: float | None = None, **frame_kwargs) -> AIPrediction:
    """Capacity Forecasting — days until this sector's connected-client
    load reaches `capacity_ceiling` at its current trend rate. Raises
    InsufficientDataError if there isn't enough history yet.

    No per-sector capacity limit is configured anywhere in the platform
    yet (that's RF-planning knowledge, not something telemetry reports),
    so without an explicit `capacity_ceiling` this heuristically assumes
    1.2x the observed peak — confidence is halved when that assumption is
    in play, and `details` says so explicitly rather than presenting a
    guessed ceiling as a known fact.
    """
    bucketed, model, trend = _fit_utilization_trend(sector, **frame_kwargs)

    ceiling_is_assumed = capacity_ceiling is None
    ceiling = capacity_ceiling if capacity_ceiling is not None else float(bucketed["connected_clients"].max()) * 1.2

    last_x_days = (bucketed.index[-1] - bucketed.index[0]).total_seconds() / 86400.0
    current_predicted = float(model.predict([[last_x_days]])[0])

    days_to_capacity = None
    if trend.slope_clients_per_day > 0 and current_predicted < ceiling:
        days_to_capacity = round((ceiling - current_predicted) / trend.slope_clients_per_day, 1)

    confidence = trend.confidence * (0.5 if ceiling_is_assumed else 1.0)

    return AIPrediction.objects.create(
        sector=sector,
        prediction_type=PredictionType.CAPACITY_FORECAST,
        predicted_value=days_to_capacity,
        confidence_score=round(confidence, 3),
        horizon="days_until_capacity",
        model_version=MODEL_VERSION,
        details={
            "assumed_capacity_ceiling_clients": round(ceiling, 1),
            "capacity_ceiling_is_assumed": ceiling_is_assumed,
            "capacity_assumption_note": (
                "No configured per-sector capacity exists yet; ceiling is a heuristic "
                "(1.2x observed peak) unless explicitly provided."
                if ceiling_is_assumed
                else None
            ),
            "trend_direction": trend.direction,
        },
    )
