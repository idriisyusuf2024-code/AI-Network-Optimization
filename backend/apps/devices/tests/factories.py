import factory
from factory.django import DjangoModelFactory

from apps.devices.models import Device, DeviceHardwareModel, DeviceStatus
from apps.towers.tests.factories import SectorFactory


class DeviceFactory(DjangoModelFactory):
    class Meta:
        model = Device
        django_get_or_create = ("mac_address",)

    sector = factory.SubFactory(SectorFactory)
    name = factory.Sequence(lambda n: f"Device {n}")
    hardware_model = DeviceHardwareModel.ROCKET_M5
    mac_address = factory.Sequence(lambda n: f"AA:BB:CC:00:00:{n:02X}")
    ip_address = factory.Sequence(lambda n: f"10.0.0.{n % 255}")
    status = DeviceStatus.ONLINE
