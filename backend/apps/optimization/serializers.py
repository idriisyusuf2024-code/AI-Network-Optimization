from rest_framework import serializers

from apps.optimization.models import OptimizationRecommendation, RFSimulation


class RFSimulationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RFSimulation
        fields = [
            "id",
            "sector",
            "simulation_type",
            "input_parameters",
            "baseline_snapshot",
            "simulated_results",
            "confidence_score",
            "computed_at",
        ]
        read_only_fields = fields


class OptimizationRecommendationSerializer(serializers.ModelSerializer):
    sector_name = serializers.CharField(source="sector.name", read_only=True)
    related_sector_name = serializers.CharField(source="related_sector.name", read_only=True, default=None)
    simulation = RFSimulationSerializer(read_only=True)

    class Meta:
        model = OptimizationRecommendation
        fields = [
            "id",
            "sector",
            "sector_name",
            "related_sector",
            "related_sector_name",
            "simulation",
            "recommendation_type",
            "current_values",
            "recommended_values",
            "expected_improvement",
            "confidence_score",
            "risk_level",
            "risk_factors",
            "rollback_plan",
            "status",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        # Machine-generated end to end; status changes only via the
        # approve/reject actions, never a direct PATCH.
        read_only_fields = fields
