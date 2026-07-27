from __future__ import annotations

import logging

from channels.generic.websocket import AsyncJsonWebsocketConsumer

logger = logging.getLogger(__name__)


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """Authenticated WebSocket endpoint for a user's own live alerts.
    Unlike `TelemetryConsumer`'s opt-in per-device/sector subscribe model,
    this auto-joins the connecting user's own `notifications.user.{id}`
    group on connect — there's nothing to choose, it's implicitly "my own
    notifications."
    """

    async def connect(self):
        user = self.scope["user"]
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.group_name = f"notifications.user.{user.id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connection.established"})

    async def disconnect(self, close_code):
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def notification_message(self, event: dict) -> None:
        """Channel layer dispatches `group_send({"type": "notification.message", ...})`
        here automatically (dots in `type` map to underscored method names).
        """
        await self.send_json(event)
