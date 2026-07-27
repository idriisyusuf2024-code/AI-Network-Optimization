from rest_framework import serializers
from rest_framework_gis.fields import GeometryField

from apps.devices.models import Device


class DeviceSerializer(serializers.ModelSerializer):
    location = GeometryField(required=False, allow_null=True)
    sector_name = serializers.CharField(source="sector.name", read_only=True, default=None)
    tower_site_name = serializers.CharField(source="sector.tower_site.name", read_only=True, default=None)

    class Meta:
        model = Device
        fields = [
            "id",
            "sector",
            "sector_name",
            "tower_site_name",
            "name",
            "hardware_model",
            "role",
            "mac_address",
            "ip_address",
            "location",
            "firmware_version",
            "status",
            "last_seen_at",
            "external_aircontrol_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "last_seen_at", "created_at", "updated_at"]
