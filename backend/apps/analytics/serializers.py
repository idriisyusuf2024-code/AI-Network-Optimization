from rest_framework import serializers

from apps.analytics.models import AIPrediction, HealthScore, RFEvent


class HealthScoreSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = HealthScore
        fields = ["id", "device", "device_name", "score", "confidence", "factors", "computed_at"]
        read_only_fields = fields


class AIPredictionSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True, default=None)
    sector_name = serializers.CharField(source="sector.name", read_only=True, default=None)

    class Meta:
        model = AIPrediction
        fields = [
            "id",
            "device",
            "device_name",
            "sector",
            "sector_name",
            "prediction_type",
            "predicted_value",
            "confidence_score",
            "horizon",
            "model_version",
            "details",
            "computed_at",
        ]
        read_only_fields = fields


class RFEventSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True, default=None)
    sector_name = serializers.CharField(source="sector.name", read_only=True, default=None)
    is_resolved = serializers.BooleanField(read_only=True)

    class Meta:
        model = RFEvent
        fields = [
            "id",
            "device",
            "device_name",
            "sector",
            "sector_name",
            "event_type",
            "severity",
            "confidence",
            "details",
            "detected_at",
            "resolved_at",
            "is_resolved",
        ]
        read_only_fields = [
            "id",
            "device",
            "device_name",
            "sector",
            "sector_name",
            "event_type",
            "severity",
            "confidence",
            "details",
            "detected_at",
            "is_resolved",
        ]
