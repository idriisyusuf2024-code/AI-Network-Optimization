import pandas as pd
import pytest
from django.utils import timezone

from apps.analytics.models import RFEvent
from apps.analytics.services.interference_detection import detect_for_device, detect_hidden_node, detect_interference
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _trend_frame(n_days=10, **kwargs):
    rows = []
    for i in range(n_days):
        rows.append(
            {
                "collected_at": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(days=i),
                "noise_floor_dbm": kwargs.get("noise_floor_dbm", lambda i: -95)(i),
                "ccq_percent": kwargs.get("ccq_percent", lambda i: 96)(i),
                "rssi_dbm": kwargs.get("rssi_dbm", lambda i: -58)(i),
            }
        )
    return pd.DataFrame(rows)


def test_detects_interference_signature():
    frame = _trend_frame(
        noise_floor_dbm=lambda i: -95 + i * 1.5,
        ccq_percent=lambda i: 97 - i * 2,
        rssi_dbm=lambda i: -58,
    )

    result = detect_interference(frame)

    assert result.detected is True
    assert result.confidence >= 0.5


def test_no_interference_when_rssi_also_drops():
    # Looks like a signal/alignment problem, not interference: RSSI drops too.
    frame = _trend_frame(
        noise_floor_dbm=lambda i: -95 + i * 1.5,
        ccq_percent=lambda i: 97 - i * 2,
        rssi_dbm=lambda i: -58 - i * 2,
    )

    result = detect_interference(frame)

    assert result.detected is False


def test_no_interference_when_stable():
    frame = _trend_frame()

    result = detect_interference(frame)

    assert result.detected is False


def test_detects_hidden_node_signature():
    frame = pd.DataFrame([{"retransmission_percent": 25, "rssi_dbm": -55, "ccq_percent": 92}])

    result = detect_hidden_node(frame)

    assert result.detected is True


def test_no_hidden_node_when_signal_is_weak():
    # High retransmissions with a weak signal is just a bad link, not a hidden node.
    frame = pd.DataFrame([{"retransmission_percent": 25, "rssi_dbm": -85, "ccq_percent": 40}])

    result = detect_hidden_node(frame)

    assert result.detected is False


def test_detect_for_device_creates_events_for_detected_signatures():
    device = DeviceFactory()
    base = timezone.now() - timezone.timedelta(days=10)
    for i in range(10):
        TelemetryReadingFactory(
            device=device,
            collected_at=base + timezone.timedelta(days=i),
            noise_floor_dbm=int(-95 + i * 1.5),
            ccq_percent=97 - i * 2,
            rssi_dbm=-58,
        )

    events = detect_for_device(device, min_samples=6)

    assert len(events) == 1
    assert events[0].event_type == "interference"
    assert RFEvent.objects.filter(device=device, event_type="interference").exists()
