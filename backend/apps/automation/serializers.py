from rest_framework import serializers

from apps.automation.models import AutomationJob, ExecutionMode
from apps.optimization.models import OptimizationRecommendation


class AutomationJobSerializer(serializers.ModelSerializer):
    recommendation_type = serializers.CharField(source="recommendation.recommendation_type", read_only=True)
    sector_name = serializers.CharField(source="recommendation.sector.name", read_only=True)
    approved_by_username = serializers.CharField(source="approved_by.username", read_only=True, default=None)

    class Meta:
        model = AutomationJob
        fields = [
            "id",
            "recommendation",
            "recommendation_type",
            "sector_name",
            "execution_mode",
            "status",
            "dry_run",
            "scheduled_for",
            "approved_by",
            "approved_by_username",
            "approved_at",
            "executed_at",
            "result",
            "rollback_of",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CreateJobSerializer(serializers.Serializer):
    recommendation = serializers.PrimaryKeyRelatedField(queryset=OptimizationRecommendation.objects.all())
    execution_mode = serializers.ChoiceField(choices=ExecutionMode.choices, default=ExecutionMode.MANUAL)
    dry_run = serializers.BooleanField(default=True)
    scheduled_for = serializers.DateTimeField(required=False, allow_null=True)
