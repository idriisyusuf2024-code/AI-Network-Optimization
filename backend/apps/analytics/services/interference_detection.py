"""Interference Detection + Hidden Node Detection — rule-based RF
signatures over recent telemetry trends, not a trained model. Both are
well-established networking heuristics distinguishing genuinely different
root causes:

- Interference: noise floor rising while RSSI holds steady but CCQ drops.
  If RSSI were dropping too, that points at a signal/alignment problem
  instead, not external interference.
- Hidden node: elevated retransmissions despite strong RSSI/CCQ — the
  radio's own link looks fine, so the collisions must be coming from a
  station it can't hear directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apps.analytics.models import RFEvent, RFEventType, Severity
from apps.analytics.services.features import device_telemetry_frame, trend_slope

MODEL_VERSION = "rule-based-v1"
MIN_SAMPLES_FOR_TREND = 6

INTERFERENCE_NOISE_FLOOR_RISE_THRESHOLD = 0.5  # dBm/day, rising
INTERFERENCE_CCQ_DROP_THRESHOLD = -1.0  # %/day, dropping
INTERFERENCE_RSSI_STABILITY_THRESHOLD = 1.5  # dBm/day; |slope| must stay below this

HIDDEN_NODE_RETRANSMISSION_THRESHOLD = 15.0  # % on the latest reading
HIDDEN_NODE_MIN_RSSI_DBM = -70
HIDDEN_NODE_MIN_CCQ_PERCENT = 80


@dataclass
class InterferenceResult:
    detected: bool
    confidence: float
    details: dict = field(default_factory=dict)


@dataclass
class HiddenNodeResult:
    detected: bool
    confidence: float
    details: dict = field(default_factory=dict)


def detect_interference(frame: pd.DataFrame) -> InterferenceResult:
    noise_slope = trend_slope(frame, "noise_floor_dbm")
    ccq_slope = trend_slope(frame, "ccq_percent")
    rssi_slope = trend_slope(frame, "rssi_dbm")

    if noise_slope is None or ccq_slope is None or rssi_slope is None:
        return InterferenceResult(detected=False, confidence=0.0, details={"reason": "insufficient trend data"})

    detected = bool(
        noise_slope > INTERFERENCE_NOISE_FLOOR_RISE_THRESHOLD
        and ccq_slope < INTERFERENCE_CCQ_DROP_THRESHOLD
        and abs(rssi_slope) < INTERFERENCE_RSSI_STABILITY_THRESHOLD
    )

    confidence = 0.0
    if detected:
        noise_margin = noise_slope / INTERFERENCE_NOISE_FLOOR_RISE_THRESHOLD
        ccq_margin = abs(ccq_slope) / abs(INTERFERENCE_CCQ_DROP_THRESHOLD)
        confidence = float(np.clip(0.5 + 0.25 * (noise_margin - 1) + 0.25 * (ccq_margin - 1), 0.5, 1.0))

    return InterferenceResult(
        detected=detected,
        confidence=round(confidence, 3),
        details={
            "noise_floor_slope_dbm_per_day": round(noise_slope, 3),
            "ccq_slope_percent_per_day": round(ccq_slope, 3),
            "rssi_slope_dbm_per_day": round(rssi_slope, 3),
        },
    )


def detect_hidden_node(frame: pd.DataFrame) -> HiddenNodeResult:
    latest = frame.iloc[-1]
    retransmission = latest.get("retransmission_percent")
    rssi = latest.get("rssi_dbm")
    ccq = latest.get("ccq_percent")

    if pd.isna(retransmission) or pd.isna(rssi) or pd.isna(ccq):
        return HiddenNodeResult(detected=False, confidence=0.0, details={"reason": "insufficient latest-reading data"})

    detected = bool(
        retransmission >= HIDDEN_NODE_RETRANSMISSION_THRESHOLD
        and rssi >= HIDDEN_NODE_MIN_RSSI_DBM
        and ccq >= HIDDEN_NODE_MIN_CCQ_PERCENT
    )

    confidence = 0.0
    if detected:
        confidence = float(np.clip(0.5 + (retransmission - HIDDEN_NODE_RETRANSMISSION_THRESHOLD) / 30, 0.5, 1.0))

    return HiddenNodeResult(
        detected=detected,
        confidence=round(confidence, 3),
        details={
            "retransmission_percent": float(retransmission),
            "rssi_dbm": float(rssi),
            "ccq_percent": float(ccq),
        },
    )


def detect_for_device(device, **frame_kwargs) -> list[RFEvent]:
    """Fetch a device's recent telemetry and persist an RFEvent for each
    signature (interference and/or hidden node) that's actually detected.
    """
    frame_kwargs.setdefault("min_samples", MIN_SAMPLES_FOR_TREND)
    frame = device_telemetry_frame(device, **frame_kwargs)
    events: list[RFEvent] = []

    interference = detect_interference(frame)
    if interference.detected:
        events.append(
            RFEvent.objects.create(
                device=device,
                sector=device.sector,
                event_type=RFEventType.INTERFERENCE,
                severity=Severity.HIGH if interference.confidence >= 0.75 else Severity.MEDIUM,
                confidence=interference.confidence,
                details={"model_version": MODEL_VERSION, **interference.details},
            )
        )

    hidden_node = detect_hidden_node(frame)
    if hidden_node.detected:
        events.append(
            RFEvent.objects.create(
                device=device,
                sector=device.sector,
                event_type=RFEventType.HIDDEN_NODE,
                severity=Severity.HIGH if hidden_node.confidence >= 0.75 else Severity.MEDIUM,
                confidence=hidden_node.confidence,
                details={"model_version": MODEL_VERSION, **hidden_node.details},
            )
        )

    return events
