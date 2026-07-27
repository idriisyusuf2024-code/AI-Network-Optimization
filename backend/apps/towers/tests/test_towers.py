import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.towers.models import TowerSite
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_read_only_role_can_list_towers():
    TowerSiteFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("tower-site-list"))

    assert response.status_code == status.HTTP_200_OK


def test_read_only_role_cannot_create_tower():
    client = _authed_client("viewer2", RoleChoices.READ_ONLY)

    response = client.post(
        reverse("tower-site-list"),
        {
            "name": "New Tower",
            "code": "TWR-999",
            "location": {"type": "Point", "coordinates": [-97.74, 30.27]},
        },
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_create_tower():
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("tower-site-list"),
        {
            "name": "New Tower",
            "code": "TWR-999",
            "location": {"type": "Point", "coordinates": [-97.74, 30.27]},
        },
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert TowerSite.objects.filter(code="TWR-999").exists()


def test_sector_list_returns_related_tower_name():
    sector = SectorFactory()
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("sector-list"))

    assert response.status_code == status.HTTP_200_OK
    result = response.data["results"][0]
    assert result["tower_site_name"] == sector.tower_site.name
