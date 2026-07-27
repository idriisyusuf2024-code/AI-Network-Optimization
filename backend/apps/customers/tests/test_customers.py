import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.customers.models import Subscriber
from apps.customers.tests.factories import SubscriberFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_list_subscribers():
    SubscriberFactory()
    client = _authed_client("exec", RoleChoices.EXECUTIVE)

    response = client.get(reverse("subscriber-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1


def test_read_only_cannot_create_subscriber():
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.post(reverse("subscriber-list"), {"account_number": "ACC-1", "full_name": "Jane Doe"}, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_operations_can_create_subscriber():
    client = _authed_client("ops", RoleChoices.OPERATIONS)

    response = client.post(reverse("subscriber-list"), {"account_number": "ACC-2", "full_name": "John Smith"}, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert Subscriber.objects.filter(account_number="ACC-2").exists()


def test_search_by_account_number():
    SubscriberFactory(account_number="ACC-999", full_name="Findable Subscriber")
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("subscriber-list"), {"search": "ACC-999"})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
