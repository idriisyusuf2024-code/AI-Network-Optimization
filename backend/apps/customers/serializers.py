from rest_framework import serializers
from rest_framework_gis.fields import GeometryField

from apps.customers.models import Subscriber


class SubscriberSerializer(serializers.ModelSerializer):
    location = GeometryField(required=False, allow_null=True)
    sector_name = serializers.CharField(source="sector.name", read_only=True, default=None)
    device_name = serializers.CharField(source="device.name", read_only=True, default=None)

    class Meta:
        model = Subscriber
        fields = [
            "id",
            "account_number",
            "full_name",
            "email",
            "phone_number",
            "service_address",
            "location",
            "sector",
            "sector_name",
            "device",
            "device_name",
            "plan_name",
            "status",
            "installed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
