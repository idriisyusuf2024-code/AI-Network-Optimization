import factory
from factory.django import DjangoModelFactory

from apps.analytics.models import AIPrediction, HealthScore, PredictionType, RFEvent, RFEventType, Severity
from apps.devices.tests.factories import DeviceFactory


class HealthScoreFactory(DjangoModelFactory):
    class Meta:
        model = HealthScore

    device = factory.SubFactory(DeviceFactory)
    score = 85.0
    confidence = 0.8
    factors = factory.LazyFunction(dict)


class AIPredictionFactory(DjangoModelFactory):
    class Meta:
        model = AIPrediction

    device = factory.SubFactory(DeviceFactory)
    prediction_type = PredictionType.CONGESTION
    predicted_value = 42.0
    confidence_score = 0.75
    model_version = "test-v1"
    details = factory.LazyFunction(dict)


class RFEventFactory(DjangoModelFactory):
    class Meta:
        model = RFEvent

    device = factory.SubFactory(DeviceFactory)
    event_type = RFEventType.INTERFERENCE
    severity = Severity.MEDIUM
    confidence = 0.8
    details = factory.LazyFunction(dict)
