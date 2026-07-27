"""Health Score Generation — an explainable weighted composite over a
device's latest telemetry plus short-term stability, not a black-box
model. NOC/RF engineers need to see *why* a score dropped, which a
trained classifier wouldn't give them for free.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apps.analytics.models import HealthScore
from apps.analytics.services.features import count_reboots, device_telemetry_frame

MODEL_VERSION = "weighted-composite-v1"

_FULL_CONFIDENCE_SAMPLE_COUNT = 20

_FACTOR_WEIGHTS = {
    "rssi": 0.25,
    "ccq": 0.25,
    "packet_loss": 0.15,
    "retransmission": 0.15,
    "uptime_stability": 0.10,
    "resource_headroom": 0.10,
}


@dataclass
class HealthScoreResult:
    score: float
    confidence: float
    factors: dict = field(default_factory=dict)


def _score_rssi(rssi_dbm: float) -> float:
    """-50dBm (excellent) -> 100, -95dBm (critical) -> 0, linear between."""
    return float(np.clip((rssi_dbm + 95) / (95 - 50) * 100, 0, 100))


def _score_percent_quality(value: float) -> float:
    return float(np.clip(value, 0, 100))


def _score_percent_penalty(value: float, *, full_penalty_at: float) -> float:
    """0% -> 100 (perfect), >= `full_penalty_at`% -> 0."""
    return float(np.clip(100 * (1 - value / full_penalty_at), 0, 100))


def compute_health_score(frame: pd.DataFrame) -> HealthScoreResult:
    """Pure computation over an already-fetched, oldest-first telemetry
    DataFrame — kept separate from `compute_for_device` so it's directly
    unit-testable against hand-built fixture frames.
    """
    latest = frame.iloc[-1]
    factors: dict[str, float] = {}

    if pd.notna(latest.get("rssi_dbm")):
        factors["rssi"] = _score_rssi(latest["rssi_dbm"])
    if pd.notna(latest.get("ccq_percent")):
        factors["ccq"] = _score_percent_quality(latest["ccq_percent"])
    if pd.notna(latest.get("packet_loss_percent")):
        factors["packet_loss"] = _score_percent_penalty(latest["packet_loss_percent"], full_penalty_at=20)
    if pd.notna(latest.get("retransmission_percent")):
        factors["retransmission"] = _score_percent_penalty(
            latest["retransmission_percent"], full_penalty_at=30
        )

    reboots = count_reboots(frame["uptime_seconds"]) if "uptime_seconds" in frame else 0
    factors["uptime_stability"] = float(np.clip(100 - reboots * 20, 0, 100))

    utilizations = [v for v in (latest.get("cpu_percent"), latest.get("memory_percent")) if pd.notna(v)]
    if utilizations:
        factors["resource_headroom"] = float(np.clip(100 - max(utilizations), 0, 100))

    present_weight_total = sum(_FACTOR_WEIGHTS[name] for name in factors)
    if present_weight_total == 0:
        score = 50.0  # no usable signal at all; neutral default rather than a fabricated extreme
    else:
        score = sum(factors[name] * _FACTOR_WEIGHTS[name] for name in factors) / present_weight_total

    sample_confidence = min(1.0, len(frame) / _FULL_CONFIDENCE_SAMPLE_COUNT)
    completeness_confidence = len(factors) / len(_FACTOR_WEIGHTS)
    confidence = round(sample_confidence * completeness_confidence, 3)

    return HealthScoreResult(score=round(score, 2), confidence=confidence, factors=factors)


def compute_for_device(device, **frame_kwargs) -> HealthScore:
    """Fetch a device's recent telemetry, score it, and persist the
    result. Propagates `InsufficientDataError` if there isn't enough
    history yet — callers should catch and skip, not fabricate a score.
    """
    frame = device_telemetry_frame(device, **frame_kwargs)
    result = compute_health_score(frame)
    return HealthScore.objects.create(
        device=device, score=result.score, confidence=result.confidence, factors=result.factors
    )
