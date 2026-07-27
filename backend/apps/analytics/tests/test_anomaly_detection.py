import numpy as np
import pandas as pd
import pytest

from apps.analytics.models import RFEvent
from apps.analytics.services.anomaly_detection import detect_anomaly, detect_for_device
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _normal_rows(n, **overrides):
    # Small Gaussian jitter, not a deterministic short-period cycle — a
    # tightly repeating pattern gives IsolationForest artificial "cluster
    # boundary" structure that isn't representative of real telemetry.
    rng = np.random.default_rng(7)
    rows = []
    for _ in range(n):
        row = {
            "rssi_dbm": -58 + rng.normal(0, 0.8),
            "ccq_percent": 96 + rng.normal(0, 0.8),
            "cpu_percent": 15 + rng.normal(0, 1.5),
            "memory_percent": 40 + rng.normal(0, 1.5),
        }
        row.update(overrides)
        rows.append(row)
    return pd.DataFrame(rows)


def test_returns_none_below_minimum_samples():
    frame = _normal_rows(10)
    assert detect_anomaly(frame) is None


def test_flags_obvious_outlier_as_the_latest_reading():
    frame = _normal_rows(25)
    outlier = pd.DataFrame([{"rssi_dbm": -98, "ccq_percent": 10, "cpu_percent": 97, "memory_percent": 95}])
    frame = pd.concat([frame, outlier], ignore_index=True)

    result = detect_anomaly(frame)

    assert result is not None
    assert result.is_anomalous is True
    assert result.confidence > 0.5


def test_does_not_flag_a_normal_latest_reading():
    frame = _normal_rows(25)

    result = detect_anomaly(frame)

    assert result is not None
    assert result.is_anomalous is False


def test_returns_none_when_no_usable_columns():
    frame = pd.DataFrame([{"collected_at": pd.Timestamp.now(tz="UTC")} for _ in range(25)])
    assert detect_anomaly(frame) is None


def test_detect_for_device_creates_rf_event_only_when_anomalous():
    device = DeviceFactory()
    for i in range(25):
        TelemetryReadingFactory(device=device, rssi_dbm=-58 + (i % 3), ccq_percent=96, cpu_percent=15, memory_percent=40)
    TelemetryReadingFactory(device=device, rssi_dbm=-98, ccq_percent=5, cpu_percent=99, memory_percent=98)

    event = detect_for_device(device)

    assert event is not None
    assert RFEvent.objects.filter(pk=event.pk, device=device, event_type="anomaly").exists()
