"""Customer Experience Scoring — the same explainable weighted-composite
shape as health scoring, but from the subscriber's perspective: signal
quality, link quality, throughput, latency, and packet loss on their
associated device.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apps.analytics.models import AIPrediction, PredictionType
from apps.analytics.services.features import device_telemetry_frame

MODEL_VERSION = "weighted-composite-v1"
_FULL_CONFIDENCE_SAMPLE_COUNT = 10

_FACTOR_WEIGHTS = {
    "signal_quality": 0.25,
    "link_quality": 0.25,
    "throughput": 0.20,
    "latency": 0.15,
    "packet_loss": 0.15,
}

_QUALITATIVE_THRESHOLDS = [
    (85, "excellent"),
    (65, "good"),
    (40, "fair"),
]


@dataclass
class CustomerExperienceResult:
    score: float
    label: str
    confidence: float
    factors: dict = field(default_factory=dict)


def _qualitative_label(score: float) -> str:
    for threshold, label in _QUALITATIVE_THRESHOLDS:
        if score >= threshold:
            return label
    return "poor"


def _score_rssi(rssi_dbm: float) -> float:
    return float(np.clip((rssi_dbm + 95) / (95 - 50) * 100, 0, 100))


def _score_throughput(tx: float | None, rx: float | None, *, expected_mbps: float = 20.0) -> float | None:
    values = [v for v in (tx, rx) if v is not None and pd.notna(v)]
    if not values:
        return None
    return float(np.clip(sum(values) / expected_mbps * 100, 0, 100))


def _score_latency(latency_ms: float) -> float:
    """20ms or better -> 100, 200ms or worse -> 0."""
    return float(np.clip(100 - (latency_ms - 20) / (200 - 20) * 100, 0, 100))


def _score_packet_loss(packet_loss_percent: float) -> float:
    return float(np.clip(100 * (1 - packet_loss_percent / 10), 0, 100))


def compute_customer_experience(frame: pd.DataFrame) -> CustomerExperienceResult:
    """Pure computation over an already-fetched, oldest-first telemetry
    DataFrame — kept separate from `compute_for_subscriber` so it's
    directly unit-testable against hand-built fixture frames.
    """
    latest = frame.iloc[-1]
    factors: dict[str, float] = {}

    if pd.notna(latest.get("rssi_dbm")):
        factors["signal_quality"] = _score_rssi(latest["rssi_dbm"])
    if pd.notna(latest.get("ccq_percent")):
        factors["link_quality"] = float(np.clip(latest["ccq_percent"], 0, 100))

    throughput_score = _score_throughput(latest.get("throughput_tx_mbps"), latest.get("throughput_rx_mbps"))
    if throughput_score is not None:
        factors["throughput"] = throughput_score

    if pd.notna(latest.get("latency_ms")):
        factors["latency"] = _score_latency(latest["latency_ms"])
    if pd.notna(latest.get("packet_loss_percent")):
        factors["packet_loss"] = _score_packet_loss(latest["packet_loss_percent"])

    present_weight_total = sum(_FACTOR_WEIGHTS[name] for name in factors)
    if present_weight_total == 0:
        score = 50.0  # no usable signal at all; neutral default rather than a fabricated extreme
    else:
        score = sum(factors[name] * _FACTOR_WEIGHTS[name] for name in factors) / present_weight_total

    sample_confidence = min(1.0, len(frame) / _FULL_CONFIDENCE_SAMPLE_COUNT)
    completeness_confidence = len(factors) / len(_FACTOR_WEIGHTS)
    confidence = round(sample_confidence * completeness_confidence, 3)

    return CustomerExperienceResult(
        score=round(score, 2),
        label=_qualitative_label(score),
        confidence=confidence,
        factors=factors,
    )


def compute_for_subscriber(subscriber, **frame_kwargs) -> AIPrediction | None:
    """Fetch the subscriber's associated device's recent telemetry, score
    their experience, and persist the result. Returns None if the
    subscriber has no associated device; propagates InsufficientDataError
    if there isn't enough history yet.
    """
    if subscriber.device_id is None:
        return None

    frame = device_telemetry_frame(subscriber.device, **frame_kwargs)
    result = compute_customer_experience(frame)

    return AIPrediction.objects.create(
        device=subscriber.device,
        sector=subscriber.sector,
        prediction_type=PredictionType.CUSTOMER_EXPERIENCE,
        predicted_value=result.score,
        confidence_score=result.confidence,
        model_version=MODEL_VERSION,
        details={
            "label": result.label,
            "factors": result.factors,
            "subscriber_id": subscriber.pk,
            "subscriber_account_number": subscriber.account_number,
        },
    )
