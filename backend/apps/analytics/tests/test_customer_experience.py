import pandas as pd
import pytest

from apps.analytics.models import AIPrediction
from apps.analytics.services.customer_experience import compute_customer_experience, compute_for_subscriber
from apps.customers.tests.factories import SubscriberFactory
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory

pytestmark = pytest.mark.django_db


def _frame(**latest):
    return pd.DataFrame([{"collected_at": pd.Timestamp.now(tz="UTC"), **latest}])


def test_excellent_experience_for_strong_link():
    frame = _frame(rssi_dbm=-52, ccq_percent=99, throughput_tx_mbps=10, throughput_rx_mbps=15, latency_ms=10, packet_loss_percent=0)

    result = compute_customer_experience(frame)

    assert result.label == "excellent"
    assert result.score >= 85


def test_poor_experience_for_degraded_link():
    frame = _frame(rssi_dbm=-93, ccq_percent=20, throughput_tx_mbps=0.5, throughput_rx_mbps=0.5, latency_ms=250, packet_loss_percent=8)

    result = compute_customer_experience(frame)

    assert result.label == "poor"
    assert result.score < 40


def test_compute_for_subscriber_returns_none_without_device():
    subscriber = SubscriberFactory(device=None)

    assert compute_for_subscriber(subscriber) is None


def test_compute_for_subscriber_persists_prediction():
    device = DeviceFactory()
    for _ in range(3):
        TelemetryReadingFactory(device=device, rssi_dbm=-55, ccq_percent=95)
    subscriber = SubscriberFactory(device=device, sector=device.sector)

    prediction = compute_for_subscriber(subscriber, min_samples=3)

    assert prediction is not None
    assert AIPrediction.objects.filter(pk=prediction.pk, prediction_type="customer_experience").exists()
    assert prediction.details["subscriber_account_number"] == subscriber.account_number
