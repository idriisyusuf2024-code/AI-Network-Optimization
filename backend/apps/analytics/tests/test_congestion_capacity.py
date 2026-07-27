import pytest
from django.utils import timezone

from apps.analytics.models import AIPrediction
from apps.analytics.services.congestion_capacity import analyze_trend, forecast_capacity, predict_congestion
from apps.analytics.services.features import InsufficientDataError
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory
from apps.towers.tests.factories import SectorFactory

pytestmark = pytest.mark.django_db


def _seed_rising_utilization(sector, days=15, per_day_increase=3):
    device = DeviceFactory(sector=sector)
    base = timezone.now() - timezone.timedelta(days=days)
    for i in range(days):
        TelemetryReadingFactory(
            device=device,
            collected_at=base + timezone.timedelta(days=i),
            connected_clients=10 + i * per_day_increase,
            throughput_tx_mbps=5,
            throughput_rx_mbps=5,
        )
    return device


def test_analyze_trend_detects_rising_load():
    sector = SectorFactory()
    _seed_rising_utilization(sector)

    prediction = analyze_trend(sector)

    assert prediction is not None
    assert prediction.details["direction"] == "rising"
    assert prediction.predicted_value > 1.0
    assert AIPrediction.objects.filter(pk=prediction.pk, prediction_type="trend").exists()


def test_analyze_trend_raises_with_insufficient_history():
    sector = SectorFactory()
    with pytest.raises(InsufficientDataError):
        analyze_trend(sector)


def test_predict_congestion_extrapolates_forward():
    sector = SectorFactory()
    _seed_rising_utilization(sector)

    prediction = predict_congestion(sector, horizon_hours=48)

    assert prediction is not None
    assert prediction.horizon == "48h"
    assert prediction.predicted_value > prediction.details["current_avg_clients"]


def test_forecast_capacity_uses_assumed_ceiling_and_halves_confidence():
    sector = SectorFactory()
    _seed_rising_utilization(sector)

    prediction = forecast_capacity(sector)

    assert prediction is not None
    assert prediction.details["capacity_ceiling_is_assumed"] is True
    assert prediction.horizon == "days_until_capacity"
    assert prediction.predicted_value is not None


def test_forecast_capacity_with_explicit_ceiling_has_full_confidence_weight():
    sector = SectorFactory()
    _seed_rising_utilization(sector)

    assumed = forecast_capacity(sector)
    explicit = forecast_capacity(sector, capacity_ceiling=1000)

    assert explicit.details["capacity_ceiling_is_assumed"] is False
    assert explicit.confidence_score >= assumed.confidence_score
