import pytest

from apps.devices.integrations.aircontrol.exceptions import AirControlConnectionError
from apps.devices.integrations.aircontrol.service import (
    DEFAULT_SECTOR_NAME,
    AirControlSyncService,
    normalize_hardware_model,
)
from apps.devices.models import Device, DeviceHardwareModel, DeviceStatus
from apps.towers.models import FrequencyBand, Sector, TowerSite

pytestmark = pytest.mark.django_db


class _FakeAirControlClient:
    def __init__(self, devices, sites=None, raise_on_sites=False):
        self._devices = devices
        self._sites = sites or []
        self._raise_on_sites = raise_on_sites

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def list_devices(self):
        return self._devices

    def list_sites(self):
        if self._raise_on_sites:
            raise AirControlConnectionError("AirControl API returned HTTP 404 for GET /api/sites")
        return self._sites


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Rocket Prism 5AC", DeviceHardwareModel.ROCKET_PRISM_5AC),
        ("RocketM5", DeviceHardwareModel.ROCKET_M5),
        ("nanobeam", DeviceHardwareModel.NANOBEAM),
        ("SomethingUnknown", DeviceHardwareModel.OTHER),
        (None, DeviceHardwareModel.OTHER),
    ],
)
def test_normalize_hardware_model(raw, expected):
    assert normalize_hardware_model(raw) == expected


def test_sync_creates_devices_with_no_site_data():
    raw_devices = [
        {"id": "ac-1", "name": "AP-Tower1", "model": "Rocket M5", "mac": "aa:bb:cc:dd:ee:01", "status": "online"},
        {"id": "ac-2", "name": "AP-Tower2", "model": "NanoBeam", "mac": "aa:bb:cc:dd:ee:02", "status": "offline"},
    ]
    service = AirControlSyncService(client=_FakeAirControlClient(raw_devices))

    result = service.sync()

    assert result["devices"] == {"created": 2, "updated": 0, "skipped": 0, "total": 2}
    assert result["sites"] == {"created": 0, "updated": 0, "skipped": 0, "total": 0}
    device = Device.objects.get(external_aircontrol_id="ac-1")
    assert device.name == "AP-Tower1"
    assert device.hardware_model == DeviceHardwareModel.ROCKET_M5
    assert device.status == DeviceStatus.ONLINE
    assert device.mac_address == "AA:BB:CC:DD:EE:01"
    assert device.sector is None


def test_sync_creates_site_with_default_sector_and_links_device():
    raw_sites = [{"id": "site-1", "name": "Sunset Ridge", "lat": 30.2672, "lng": -97.7431}]
    raw_devices = [
        {"id": "ac-1", "name": "AP-1", "model": "Rocket M5", "status": "online", "site_id": "site-1"},
    ]
    service = AirControlSyncService(client=_FakeAirControlClient(raw_devices, sites=raw_sites))

    result = service.sync()

    assert result["sites"] == {"created": 1, "updated": 0, "skipped": 0, "total": 1}
    assert result["devices"] == {"created": 1, "updated": 0, "skipped": 0, "total": 1}

    tower = TowerSite.objects.get(external_aircontrol_id="site-1")
    assert tower.name == "Sunset Ridge"
    assert tower.location is not None

    sector = Sector.objects.get(tower_site=tower, name=DEFAULT_SECTOR_NAME)
    assert sector.frequency_band == FrequencyBand.UNKNOWN

    device = Device.objects.get(external_aircontrol_id="ac-1")
    assert device.sector_id == sector.id


def test_sync_creates_site_without_coordinates():
    raw_sites = [{"id": "site-2", "name": "No GPS Site"}]
    service = AirControlSyncService(client=_FakeAirControlClient([], sites=raw_sites))

    service.sync()

    tower = TowerSite.objects.get(external_aircontrol_id="site-2")
    assert tower.location is None


def test_sync_devices_still_works_when_sites_endpoint_unavailable():
    raw_devices = [{"id": "ac-1", "name": "AP-1", "model": "Rocket M5", "status": "online"}]
    service = AirControlSyncService(client=_FakeAirControlClient(raw_devices, raise_on_sites=True))

    result = service.sync()

    assert result["sites"] == {"created": 0, "updated": 0, "skipped": 0, "total": 0}
    assert result["devices"]["created"] == 1
    assert Device.objects.filter(external_aircontrol_id="ac-1").exists()


def test_sync_is_idempotent_and_updates_existing_records():
    raw_sites = [{"id": "site-1", "name": "Sunset Ridge", "lat": 30.2672, "lng": -97.7431}]
    raw_devices = [{"id": "ac-1", "name": "AP-1", "model": "Rocket M5", "status": "online", "site_id": "site-1"}]
    AirControlSyncService(client=_FakeAirControlClient(raw_devices, sites=raw_sites)).sync()

    updated_devices = [
        {"id": "ac-1", "name": "AP-1-Renamed", "model": "Rocket M5", "status": "offline", "site_id": "site-1"}
    ]
    result = AirControlSyncService(client=_FakeAirControlClient(updated_devices, sites=raw_sites)).sync()

    assert result["sites"] == {"created": 0, "updated": 1, "skipped": 0, "total": 1}
    assert result["devices"] == {"created": 0, "updated": 1, "skipped": 0, "total": 1}
    assert TowerSite.objects.count() == 1
    assert Sector.objects.count() == 1
    assert Device.objects.count() == 1
    device = Device.objects.get(external_aircontrol_id="ac-1")
    assert device.name == "AP-1-Renamed"
    assert device.status == DeviceStatus.OFFLINE


def test_sync_skips_devices_without_id_or_mac():
    service = AirControlSyncService(client=_FakeAirControlClient([{"name": "no-identifier"}]))

    result = service.sync()

    assert result["devices"] == {"created": 0, "updated": 0, "skipped": 1, "total": 1}
    assert Device.objects.count() == 0


def test_sync_skips_sites_without_id():
    service = AirControlSyncService(client=_FakeAirControlClient([], sites=[{"name": "no-identifier"}]))

    result = service.sync()

    assert result["sites"] == {"created": 0, "updated": 0, "skipped": 1, "total": 1}
    assert TowerSite.objects.count() == 0


def test_sync_dry_run_does_not_write_to_database():
    raw_sites = [{"id": "site-1", "name": "Sunset Ridge", "lat": 30.2672, "lng": -97.7431}]
    raw_devices = [{"id": "ac-1", "name": "AP-1", "model": "Rocket M5", "status": "online", "site_id": "site-1"}]

    result = AirControlSyncService(client=_FakeAirControlClient(raw_devices, sites=raw_sites)).sync(dry_run=True)

    assert result["sites"]["created"] == 1
    assert result["devices"]["created"] == 1
    assert TowerSite.objects.count() == 0
    assert Device.objects.count() == 0
