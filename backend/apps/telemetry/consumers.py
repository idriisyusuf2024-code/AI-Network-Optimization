from __future__ import annotations

import logging

from channels.generic.websocket import AsyncJsonWebsocketConsumer

logger = logging.getLogger(__name__)


class TelemetryConsumer(AsyncJsonWebsocketConsumer):
    """Authenticated WebSocket endpoint for live telemetry. Clients
    subscribe to specific devices/sectors rather than one global firehose,
    so this scales to the real fleet size — a dashboard only receives
    updates for what it's actually displaying::

        {"action": "subscribe", "device_id": 5}
        {"action": "subscribe", "sector_id": 2}
        {"action": "unsubscribe", "device_id": 5}
    """

    async def connect(self):
        # Set before the auth check: `disconnect()` is still invoked by
        # Channels even when `connect()` rejects the connection via
        # `close()`, and it reads this attribute.
        self.subscribed_groups: set[str] = set()

        if not self.scope["user"] or not self.scope["user"].is_authenticated:
            await self.close(code=4401)
            return
        await self.accept()
        await self.send_json({"type": "connection.established"})

    async def disconnect(self, close_code):
        for group_name in list(self.subscribed_groups):
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")
        group_name = self._group_name(content)
        if group_name is None:
            await self.send_json({"type": "error", "detail": "specify device_id or sector_id"})
            return

        if action == "subscribe":
            await self.channel_layer.group_add(group_name, self.channel_name)
            self.subscribed_groups.add(group_name)
            await self.send_json({"type": "subscribed", "group": group_name})
        elif action == "unsubscribe":
            await self.channel_layer.group_discard(group_name, self.channel_name)
            self.subscribed_groups.discard(group_name)
            await self.send_json({"type": "unsubscribed", "group": group_name})
        else:
            await self.send_json({"type": "error", "detail": f"unknown action {action!r}"})

    @staticmethod
    def _group_name(content: dict) -> str | None:
        if content.get("device_id") is not None:
            return f"telemetry.device.{content['device_id']}"
        if content.get("sector_id") is not None:
            return f"telemetry.sector.{content['sector_id']}"
        return None

    async def telemetry_reading(self, event: dict) -> None:
        """Channel layer dispatches `group_send({"type": "telemetry.reading", ...})`
        here automatically (dots in `type` map to underscored method names).
        """
        await self.send_json(event)
