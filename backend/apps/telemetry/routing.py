from django.urls import re_path

from apps.telemetry.consumers import TelemetryConsumer

websocket_urlpatterns = [
    re_path(r"^ws/telemetry/?$", TelemetryConsumer.as_asgi()),
]
