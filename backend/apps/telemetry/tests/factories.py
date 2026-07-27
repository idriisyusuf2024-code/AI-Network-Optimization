import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.models import TelemetryReading, TelemetrySource


class TelemetryReadingFactory(DjangoModelFactory):
    class Meta:
        model = TelemetryReading

    device = factory.SubFactory(DeviceFactory)
    collected_at = factory.LazyFunction(timezone.now)
    source = TelemetrySource.AIRCONTROL
    status = "online"
    rssi_dbm = -58
    ccq_percent = 97.5
    cpu_percent = 12.0
