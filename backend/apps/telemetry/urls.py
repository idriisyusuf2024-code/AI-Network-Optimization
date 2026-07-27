from django.urls import path

from apps.telemetry.views import TelemetryCollectView, TelemetryReadingListView

urlpatterns = [
    path("telemetry/", TelemetryReadingListView.as_view(), name="telemetry-list"),
    path("telemetry/collect/", TelemetryCollectView.as_view(), name="telemetry-collect"),
]
