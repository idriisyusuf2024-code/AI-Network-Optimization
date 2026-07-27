from django.contrib import admin

from apps.optimization.models import OptimizationRecommendation, RFSimulation


@admin.register(RFSimulation)
class RFSimulationAdmin(admin.ModelAdmin):
    list_display = ["simulation_type", "sector", "confidence_score", "computed_at"]
    list_filter = ["simulation_type"]
    readonly_fields = [f.name for f in RFSimulation._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(OptimizationRecommendation)
class OptimizationRecommendationAdmin(admin.ModelAdmin):
    list_display = [
        "recommendation_type",
        "sector",
        "status",
        "risk_level",
        "confidence_score",
        "created_at",
    ]
    list_filter = ["recommendation_type", "status", "risk_level"]
    readonly_fields = [
        "sector",
        "related_sector",
        "simulation",
        "recommendation_type",
        "current_values",
        "recommended_values",
        "expected_improvement",
        "confidence_score",
        "risk_level",
        "risk_factors",
        "rollback_plan",
        "created_at",
        "updated_at",
    ]

    def has_add_permission(self, request):
        return False
