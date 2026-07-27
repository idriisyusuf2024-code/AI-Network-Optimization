"""SCAFFOLD — inert until real labeled failure data exists.

Hardware failure risk currently ships as a heuristic (see
`../services/hardware_failure_risk.py`) because there is no labeled
failure history anywhere — real or synthetic — to train a supervised
classifier on. This module is what a real XGBoost classifier training
pipeline looks like, reusing the same telemetry feature extraction, so
swapping the heuristic for a trained model later is a config change, not
a rewrite.

To make this real, you need a way to know, for a given device, WHEN it
actually failed (not just its current status) — e.g. a dedicated
`HardwareFailureEvent(device, failed_at, reason)` model, or a `failed_at`
timestamp field on `Device`. Neither exists yet. Once one does:

1. Implement `_gather_labeled_examples()` below to pull (feature_vector,
   failed_within_window) pairs — positive examples from devices that
   failed, using telemetry from *before* the failure; negative examples
   from devices that kept running healthily over an equivalent window.
2. Add a management command that calls `train()` and persists the result
   (e.g. via `joblib.dump`), and point `hardware_failure_risk.compute_for_device`
   at the trained model instead of (or blended with) the heuristic,
   bumping `MODEL_VERSION` there.

Calling `train()` today raises `NotImplementedError` from
`_gather_labeled_examples()` — that's intentional, not a bug.
"""

from __future__ import annotations

import pandas as pd
import xgboost as xgb

from apps.analytics.services.features import count_reboots, trend_slope

FEATURE_NAMES = [
    "cpu_trend_slope",
    "temperature_trend_slope",
    "reboot_count",
    "avg_rssi_dbm",
    "avg_ccq_percent",
    "avg_cpu_percent",
    "avg_memory_percent",
    "sample_count",
]


def extract_features(frame: pd.DataFrame) -> dict[str, float]:
    """Turn a device's telemetry window into the fixed-length numeric
    feature vector a classifier would train/predict on. This part is
    real and reusable today — it's the *labels* that don't exist yet.
    """
    return {
        "cpu_trend_slope": trend_slope(frame, "cpu_percent") or 0.0,
        "temperature_trend_slope": trend_slope(frame, "temperature_celsius") or 0.0,
        "reboot_count": float(count_reboots(frame["uptime_seconds"]) if "uptime_seconds" in frame else 0),
        "avg_rssi_dbm": float(frame["rssi_dbm"].mean()) if "rssi_dbm" in frame else 0.0,
        "avg_ccq_percent": float(frame["ccq_percent"].mean()) if "ccq_percent" in frame else 0.0,
        "avg_cpu_percent": float(frame["cpu_percent"].mean()) if "cpu_percent" in frame else 0.0,
        "avg_memory_percent": float(frame["memory_percent"].mean()) if "memory_percent" in frame else 0.0,
        "sample_count": float(len(frame)),
    }


def _gather_labeled_examples() -> tuple[pd.DataFrame, pd.Series]:
    """Would return (X, y) — one row per device-window, `y` = 1 if the
    device failed within the prediction horizon after that window, else
    0. Not implemented: there's nowhere in the schema yet that records
    *when* a device failed, only its current status.
    """
    raise NotImplementedError(
        "No labeled hardware-failure data source exists yet. Add a way to record "
        "when a device actually failed (e.g. a HardwareFailureEvent model with a "
        "failed_at timestamp, or a Device.failed_at field), then implement this "
        "function to build (features, label) pairs from telemetry preceding each "
        "failure plus an equal-sized sample of healthy device windows."
    )


def train() -> xgb.XGBClassifier:
    """Fit and return an XGBoost classifier on real labeled examples.
    Raises NotImplementedError via `_gather_labeled_examples()` until
    labeled failure data exists — see the module docstring.
    """
    X, y = _gather_labeled_examples()
    model = xgb.XGBClassifier(n_estimators=100, max_depth=4, learning_rate=0.1, eval_metric="logloss")
    model.fit(X[FEATURE_NAMES], y)
    return model
