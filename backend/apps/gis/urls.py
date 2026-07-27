from django.urls import path

from apps.gis.views import CoverageView, InterferenceHeatmapView, NetworkMapView

urlpatterns = [
    path("gis/network-map/", NetworkMapView.as_view(), name="gis-network-map"),
    path("gis/coverage/", CoverageView.as_view(), name="gis-coverage"),
    path("gis/interference-heatmap/", InterferenceHeatmapView.as_view(), name="gis-interference-heatmap"),
]
