import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.notifications.services import notify_roles
from config.asgi import application

pytestmark = pytest.mark.django_db(transaction=True)


def _get_access_token(username: str, password: str = "S3curePassw0rd!") -> str:
    client = APIClient()
    response = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json")
    return response.data["access"]


def test_websocket_requires_authentication():
    async def scenario():
        communicator = WebsocketCommunicator(application, "/ws/notifications/")
        connected, _ = await communicator.connect()
        assert connected is False
        await communicator.disconnect()

    async_to_sync(scenario)()


def test_websocket_auto_joins_own_group_and_receives_notification():
    UserFactory(username="notifyuser", role=RoleChoices.RF_ENGINEER, password="S3curePassw0rd!")
    token = _get_access_token("notifyuser")

    async def scenario():
        communicator = WebsocketCommunicator(application, f"/ws/notifications/?token={token}")
        connected, _ = await communicator.connect()
        assert connected is True

        hello = await communicator.receive_json_from()
        assert hello["type"] == "connection.established"

        await database_sync_to_async(notify_roles)(
            [RoleChoices.RF_ENGINEER],
            notification_type="rf_event",
            title="Test alert",
            message="something happened",
        )

        message = await communicator.receive_json_from(timeout=5)
        assert message["type"] == "notification.message"
        assert message["title"] == "Test alert"

        await communicator.disconnect()

    async_to_sync(scenario)()


def test_websocket_does_not_receive_other_users_notifications():
    UserFactory(username="quietuser", role=RoleChoices.NOC_ENGINEER, password="S3curePassw0rd!")
    token = _get_access_token("quietuser")

    async def scenario():
        communicator = WebsocketCommunicator(application, f"/ws/notifications/?token={token}")
        await communicator.connect()
        await communicator.receive_json_from()  # connection.established

        await database_sync_to_async(notify_roles)(
            [RoleChoices.RF_ENGINEER],
            notification_type="rf_event",
            title="Not for you",
            message="should not arrive",
        )

        assert await communicator.receive_nothing(timeout=1)

        await communicator.disconnect()

    async_to_sync(scenario)()
