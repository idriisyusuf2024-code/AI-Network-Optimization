from django.urls import re_path

from apps.api.consumers import SystemHealthConsumer
from apps.notifications.routing import websocket_urlpatterns as notifications_websocket_urlpatterns
from apps.telemetry.routing import websocket_urlpatterns as telemetry_websocket_urlpatterns

websocket_urlpatterns = [
    re_path(r"^ws/system/health/?$", SystemHealthConsumer.as_asgi()),
    *telemetry_websocket_urlpatterns,
    *notifications_websocket_urlpatterns,
]
