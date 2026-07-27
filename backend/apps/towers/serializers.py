from rest_framework import serializers

from apps.gis.serializers import BaseGeoFeatureSerializer
from apps.towers.models import Sector, TowerSite


class TowerSiteSerializer(BaseGeoFeatureSerializer):
    sector_count = serializers.IntegerField(source="sectors.count", read_only=True)

    class Meta:
        model = TowerSite
        geo_field = "location"
        fields = [
            "id",
            "name",
            "code",
            "location",
            "elevation_meters",
            "address",
            "status",
            "external_aircontrol_id",
            "sector_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SectorSerializer(serializers.ModelSerializer):
    tower_site_name = serializers.CharField(source="tower_site.name", read_only=True)

    class Meta:
        model = Sector
        fields = [
            "id",
            "tower_site",
            "tower_site_name",
            "name",
            "azimuth_degrees",
            "beamwidth_degrees",
            "frequency_band",
            "center_frequency_mhz",
            "channel_width_mhz",
            "tx_power_dbm",
            "antenna_gain_dbi",
            "status",
            "external_aircontrol_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
