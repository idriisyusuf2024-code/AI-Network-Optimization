import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.devices.tests.factories import DeviceFactory
from apps.telemetry.collectors.base import CollectedReading
from apps.telemetry.models import TelemetrySource
from apps.telemetry.services.ingestion import record_reading
from config.asgi import application

pytestmark = pytest.mark.django_db(transaction=True)


def _get_access_token(username: str, password: str = "S3curePassw0rd!") -> str:
    client = APIClient()
    response = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json")
    return response.data["access"]


def test_websocket_requires_authentication():
    async def scenario():
        communicator = WebsocketCommunicator(application, "/ws/telemetry/")
        connected, _ = await communicator.connect()
        assert connected is False
        await communicator.disconnect()

    async_to_sync(scenario)()


def test_websocket_subscribe_and_receive_device_reading():
    UserFactory(username="wsuser", password="S3curePassw0rd!")
    device = DeviceFactory()
    token = _get_access_token("wsuser")

    async def scenario():
        communicator = WebsocketCommunicator(application, f"/ws/telemetry/?token={token}")
        connected, _ = await communicator.connect()
        assert connected is True

        hello = await communicator.receive_json_from()
        assert hello["type"] == "connection.established"

        await communicator.send_json_to({"action": "subscribe", "device_id": device.pk})
        ack = await communicator.receive_json_from()
        assert ack == {"type": "subscribed", "group": f"telemetry.device.{device.pk}"}

        await database_sync_to_async(record_reading)(
            device, CollectedReading(status="online", rssi_dbm=-61), TelemetrySource.AIRCONTROL
        )

        message = await communicator.receive_json_from(timeout=5)
        assert message["type"] == "telemetry.reading"
        assert message["device_id"] == device.pk
        assert message["rssi_dbm"] == -61

        await communicator.disconnect()

    async_to_sync(scenario)()


def test_websocket_sector_subscription_also_receives_device_reading():
    UserFactory(username="wsuser3", password="S3curePassw0rd!")
    device = DeviceFactory()
    token = _get_access_token("wsuser3")

    async def scenario():
        communicator = WebsocketCommunicator(application, f"/ws/telemetry/?token={token}")
        await communicator.connect()
        await communicator.receive_json_from()  # connection.established

        await communicator.send_json_to({"action": "subscribe", "sector_id": device.sector_id})
        await communicator.receive_json_from()  # subscribed ack

        await database_sync_to_async(record_reading)(
            device, CollectedReading(status="online"), TelemetrySource.AIRCONTROL
        )

        message = await communicator.receive_json_from(timeout=5)
        assert message["type"] == "telemetry.reading"
        assert message["sector_id"] == device.sector_id

        await communicator.disconnect()

    async_to_sync(scenario)()


def test_websocket_unknown_action_returns_error():
    UserFactory(username="wsuser2", password="S3curePassw0rd!")
    token = _get_access_token("wsuser2")

    async def scenario():
        communicator = WebsocketCommunicator(application, f"/ws/telemetry/?token={token}")
        await communicator.connect()
        await communicator.receive_json_from()  # connection.established

        await communicator.send_json_to({"action": "bogus", "device_id": 1})
        response = await communicator.receive_json_from()
        assert response["type"] == "error"

        await communicator.disconnect()

    async_to_sync(scenario)()
