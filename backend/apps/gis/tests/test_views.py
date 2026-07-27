import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.analytics.tests.factories import RFEventFactory
from apps.customers.tests.factories import SubscriberFactory
from apps.devices.tests.factories import DeviceFactory
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_network_map_requires_authentication():
    client = APIClient()

    response = client.get(reverse("gis-network-map"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_network_map_combines_towers_devices_subscribers():
    tower = TowerSiteFactory(location=Point(-97.74, 30.27))
    sector = SectorFactory(tower_site=tower)
    DeviceFactory(sector=sector, location=Point(-97.741, 30.271))
    SubscriberFactory(sector=sector, location=Point(-97.742, 30.272))
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("gis-network-map"))

    assert response.status_code == status.HTTP_200_OK
    layers = {f["properties"]["layer"] for f in response.data["features"]}
    assert layers == {"tower", "device", "subscriber"}


def test_network_map_filters_by_tower_site():
    tower_a = TowerSiteFactory(location=Point(-97.74, 30.27))
    tower_b = TowerSiteFactory(location=Point(-98.0, 30.5))
    client = _authed_client("viewer2", RoleChoices.READ_ONLY)

    response = client.get(reverse("gis-network-map"), {"tower_site": tower_a.pk})

    assert response.status_code == status.HTTP_200_OK
    tower_ids = {f["properties"]["id"] for f in response.data["features"] if f["properties"]["layer"] == "tower"}
    assert tower_ids == {tower_a.pk}
    assert tower_b.pk not in tower_ids


def test_coverage_endpoint_omits_unconfigured_sectors():
    tower = TowerSiteFactory(location=Point(-97.74, 30.27))
    SectorFactory(tower_site=tower, tx_power_dbm=None)
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.get(reverse("gis-coverage"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["features"] == []


def test_coverage_endpoint_returns_polygon_for_configured_sector():
    tower = TowerSiteFactory(location=Point(-97.74, 30.27))
    sector = SectorFactory(tower_site=tower)
    client = _authed_client("rfeng2", RoleChoices.RF_ENGINEER)

    response = client.get(reverse("gis-coverage"))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["features"]) == 1
    assert response.data["features"][0]["properties"]["sector_id"] == sector.pk
    assert response.data["features"][0]["geometry"]["type"] == "Polygon"


def test_interference_heatmap_endpoint():
    device = DeviceFactory(location=Point(-97.74, 30.27), sector=None)
    RFEventFactory(device=device, sector=None)
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("gis-interference-heatmap"), {"hours": 24})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["hours"] == 24
    assert len(response.data["points"]) == 1
