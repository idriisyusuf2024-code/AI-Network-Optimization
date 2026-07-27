import json

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.customers.models import Subscriber
from apps.devices.models import Device
from apps.gis.services.coverage import sector_coverage_polygon
from apps.gis.services.heatmap import interference_heatmap_points
from apps.towers.models import Sector, TowerSite


def _feature(geometry, properties: dict) -> dict:
    return {"type": "Feature", "geometry": json.loads(geometry.geojson), "properties": properties}


class NetworkMapView(APIView):
    """One combined `FeatureCollection` of towers, devices, and
    subscribers — saves a map render three separate round-trips. Built by
    hand rather than through a DRF serializer since it spans three
    unrelated models with different property shapes.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        tower_site_id = request.query_params.get("tower_site")

        towers = TowerSite.objects.filter(location__isnull=False)
        devices = Device.objects.filter(location__isnull=False).select_related("sector__tower_site")
        subscribers = Subscriber.objects.filter(location__isnull=False).select_related("sector__tower_site")
        if tower_site_id:
            towers = towers.filter(pk=tower_site_id)
            devices = devices.filter(sector__tower_site_id=tower_site_id)
            subscribers = subscribers.filter(sector__tower_site_id=tower_site_id)

        features = [
            _feature(tower.location, {"layer": "tower", "id": tower.pk, "name": tower.name, "status": tower.status})
            for tower in towers
        ]
        features += [
            _feature(
                device.location,
                {
                    "layer": "device",
                    "id": device.pk,
                    "name": device.name,
                    "status": device.status,
                    "sector_id": device.sector_id,
                },
            )
            for device in devices
        ]
        features += [
            _feature(
                subscriber.location,
                {
                    "layer": "subscriber",
                    "id": subscriber.pk,
                    "name": subscriber.full_name,
                    "status": subscriber.status,
                    "sector_id": subscriber.sector_id,
                },
            )
            for subscriber in subscribers
        ]

        return Response({"type": "FeatureCollection", "features": features})


class CoverageView(APIView):
    """FeatureCollection of sector coverage wedge polygons. Sectors that
    aren't RF-configured or whose tower has no coordinates are silently
    omitted (`sector_coverage_polygon` returns `None` for those) rather
    than failing the whole request.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        sectors = Sector.objects.select_related("tower_site").all()
        tower_site_id = request.query_params.get("tower_site")
        status_filter = request.query_params.get("status")
        if tower_site_id:
            sectors = sectors.filter(tower_site_id=tower_site_id)
        if status_filter:
            sectors = sectors.filter(status=status_filter)

        features = []
        for sector in sectors:
            polygon = sector_coverage_polygon(sector)
            if polygon is None:
                continue
            features.append(
                _feature(
                    polygon,
                    {
                        "layer": "coverage",
                        "sector_id": sector.pk,
                        "sector_name": sector.name,
                        "tower_site_id": sector.tower_site_id,
                    },
                )
            )

        return Response({"type": "FeatureCollection", "features": features})


class InterferenceHeatmapView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        hours = int(request.query_params.get("hours", 24))
        points = interference_heatmap_points(hours=hours)
        return Response({"hours": hours, "points": points})
