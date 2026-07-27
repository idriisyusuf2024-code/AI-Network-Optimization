import json

from channels.generic.websocket import AsyncJsonWebsocketConsumer


class SystemHealthConsumer(AsyncJsonWebsocketConsumer):
    """Minimal authenticated WebSocket endpoint proving the Channels/ASGI
    stack is wired end-to-end. Real-time telemetry/alert streaming
    consumers are added in Phase 2/5.
    """

    async def connect(self):
        if not self.scope["user"] or not self.scope["user"].is_authenticated:
            await self.close(code=4401)
            return
        await self.accept()
        await self.send_json({"type": "connection.established", "detail": "AWNOS realtime channel connected"})

    async def receive(self, text_data=None, bytes_data=None):
        if text_data is None:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send_json({"type": "error", "detail": "invalid JSON payload"})
            return
        if payload.get("type") == "ping":
            await self.send_json({"type": "pong"})
