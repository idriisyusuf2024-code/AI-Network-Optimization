"""Hardware Failure Prediction — a transparent, explainable heuristic risk
score (`model_version="heuristic-v1"`), *not* a trained classifier: there
is no labeled failure history anywhere (real or synthetic) to train a
supervised model on yet. See `apps/analytics/ml/train_hardware_failure_model.py`
for the scaffolded training pipeline that becomes real once labeled
failures exist — swapping it in then is a config change, not a rewrite.

Firmware version is recorded in the output for context but deliberately
NOT scored as a risk factor — reliably estimating "how old" an arbitrary
vendor version string is without a real release-date lookup would be
fabricating a signal, not measuring one.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from django.utils import timezone

from apps.analytics.models import AIPrediction, PredictionType
from apps.analytics.services.features import count_reboots, device_telemetry_frame, trend_slope

MODEL_VERSION = "heuristic-v1"
MIN_SAMPLES_FOR_RISK = 6

_RISK_WEIGHTS = {
    "cpu_trend": 0.30,
    "temperature_trend": 0.25,
    "reboot_frequency": 0.30,
    "last_seen_gap": 0.15,
}


@dataclass
class HardwareRiskResult:
    risk_score: float  # 0-100, higher = more at-risk
    risk_level: str  # "low" | "medium" | "high" | "critical"
    confidence: float
    factors: dict = field(default_factory=dict)


def _risk_level(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "medium"
    return "low"


def compute_hardware_risk(frame: pd.DataFrame, *, as_of=None) -> HardwareRiskResult:
    """Pure computation over an already-fetched, oldest-first telemetry
    DataFrame — kept separate from `compute_for_device` so it's directly
    unit-testable against hand-built fixture frames.
    """
    as_of = as_of or timezone.now()
    factors: dict[str, float] = {}

    cpu_slope = trend_slope(frame, "cpu_percent")
    if cpu_slope is not None:
        # 4%/day sustained rise -> full risk contribution
        factors["cpu_trend"] = float(np.clip(cpu_slope / 4 * 100, 0, 100))

    temperature_slope = trend_slope(frame, "temperature_celsius")
    if temperature_slope is not None:
        # 1.5 degC/day sustained rise -> full risk contribution
        factors["temperature_trend"] = float(np.clip(temperature_slope / 1.5 * 100, 0, 100))

    reboots = count_reboots(frame["uptime_seconds"]) if "uptime_seconds" in frame else 0
    factors["reboot_frequency"] = float(np.clip(reboots * 25, 0, 100))

    collected_at = pd.to_datetime(frame["collected_at"])
    if len(collected_at) >= 2:
        expected_interval_hours = float(collected_at.diff().dropna().dt.total_seconds().median() / 3600.0) or 1.0
        actual_gap_hours = (as_of - collected_at.iloc[-1].to_pydatetime()).total_seconds() / 3600.0
        gap_ratio = actual_gap_hours / expected_interval_hours if expected_interval_hours > 0 else 1.0
        factors["last_seen_gap"] = float(np.clip((gap_ratio - 1) * 50, 0, 100))

    present_weight_total = sum(_RISK_WEIGHTS[name] for name in factors)
    risk_score = (
        0.0
        if present_weight_total == 0
        else sum(factors[name] * _RISK_WEIGHTS[name] for name in factors) / present_weight_total
    )

    sample_confidence = min(1.0, len(frame) / (MIN_SAMPLES_FOR_RISK * 2))
    completeness_confidence = len(factors) / len(_RISK_WEIGHTS)
    confidence = round(sample_confidence * completeness_confidence, 3)

    return HardwareRiskResult(
        risk_score=round(risk_score, 2),
        risk_level=_risk_level(risk_score),
        confidence=confidence,
        factors=factors,
    )


def compute_for_device(device, **frame_kwargs) -> AIPrediction:
    """Fetch a device's recent telemetry, score its hardware risk, and
    persist the result. Propagates `InsufficientDataError` if there isn't
    enough history yet.
    """
    frame_kwargs.setdefault("min_samples", MIN_SAMPLES_FOR_RISK)
    frame = device_telemetry_frame(device, **frame_kwargs)
    result = compute_hardware_risk(frame)

    return AIPrediction.objects.create(
        device=device,
        prediction_type=PredictionType.HARDWARE_FAILURE,
        predicted_value=result.risk_score,
        confidence_score=result.confidence,
        model_version=MODEL_VERSION,
        details={
            "risk_level": result.risk_level,
            "factors": result.factors,
            "firmware_version": device.firmware_version,
        },
    )
