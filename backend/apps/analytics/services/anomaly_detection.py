"""Anomaly Detection — sklearn IsolationForest fit on a device's own
recent multi-dimensional telemetry. Unsupervised, so it needs no labeled
failure/anomaly data, just enough history to establish what "normal"
looks like for that specific device.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from apps.analytics.models import RFEvent, RFEventType, Severity
from apps.analytics.services.features import device_telemetry_frame

MODEL_VERSION = "isolation-forest-v1"
MIN_SAMPLES_FOR_ANOMALY_DETECTION = 20

_FEATURE_COLUMNS = [
    "rssi_dbm",
    "snr_db",
    "ccq_percent",
    "noise_floor_dbm",
    "cpu_percent",
    "memory_percent",
    "connected_clients",
    "throughput_tx_mbps",
    "throughput_rx_mbps",
    "retransmission_percent",
    "latency_ms",
    "packet_loss_percent",
]


@dataclass
class AnomalyResult:
    is_anomalous: bool
    anomaly_score: float  # raw decision_function value; more negative = more anomalous
    confidence: float
    contributing_features: dict = field(default_factory=dict)


def detect_anomaly(frame: pd.DataFrame) -> AnomalyResult | None:
    """Pure computation over an already-fetched, oldest-first DataFrame.
    Returns None if there isn't enough usable numeric data even though the
    row count passed the earlier `InsufficientDataError` check (e.g. every
    feature column this device reports is mostly null).
    """
    available_columns = [
        column
        for column in _FEATURE_COLUMNS
        if column in frame and frame[column].notna().sum() >= len(frame) * 0.5
    ]
    if not available_columns or len(frame) < MIN_SAMPLES_FOR_ANOMALY_DETECTION:
        return None

    numeric = frame[available_columns].apply(pd.to_numeric, errors="coerce")
    numeric = numeric.fillna(numeric.median(numeric_only=True)).fillna(0)

    model = IsolationForest(n_estimators=100, contamination="auto", random_state=42).fit(numeric)
    scores = model.decision_function(numeric)

    # `contamination="auto"` applies a fixed decision boundary from the
    # original iForest paper, calibrated for much larger datasets than one
    # device's telemetry window — at n~20-30 it flags a real fraction of
    # genuinely normal points by chance. Determining "anomalous" from how
    # many standard deviations the latest score sits from *this device's
    # own* score distribution is better suited to small per-device samples.
    latest_score = float(scores[-1])
    score_std = float(np.std(scores)) or 1e-6
    z = abs((latest_score - float(np.mean(scores))) / score_std)
    confidence = float(np.clip(z / 3, 0, 1))

    return AnomalyResult(
        is_anomalous=bool(z > 2.5),
        anomaly_score=latest_score,
        confidence=round(confidence, 3),
        contributing_features={col: float(numeric[col].iloc[-1]) for col in available_columns},
    )


def detect_for_device(device, **frame_kwargs) -> RFEvent | None:
    """Fetch a device's recent telemetry, run anomaly detection, and
    persist an RFEvent only when the latest reading is actually flagged
    anomalous. Returns None when there's not enough data, no usable
    features, or the latest reading isn't anomalous.
    """
    frame_kwargs.setdefault("min_samples", MIN_SAMPLES_FOR_ANOMALY_DETECTION)
    frame = device_telemetry_frame(device, **frame_kwargs)
    result = detect_anomaly(frame)
    if result is None or not result.is_anomalous:
        return None

    severity = Severity.HIGH if result.confidence >= 0.66 else Severity.MEDIUM
    return RFEvent.objects.create(
        device=device,
        sector=device.sector,
        event_type=RFEventType.ANOMALY,
        severity=severity,
        confidence=result.confidence,
        details={
            "model_version": MODEL_VERSION,
            "anomaly_score": result.anomaly_score,
            "contributing_features": result.contributing_features,
        },
    )
