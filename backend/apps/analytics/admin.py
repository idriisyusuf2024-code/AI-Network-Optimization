from django.contrib import admin

from apps.analytics.models import AIPrediction, HealthScore, RFEvent


@admin.register(HealthScore)
class HealthScoreAdmin(admin.ModelAdmin):
    list_display = ["device", "score", "confidence", "computed_at"]
    list_filter = ["computed_at"]
    search_fields = ["device__name"]
    readonly_fields = [f.name for f in HealthScore._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AIPrediction)
class AIPredictionAdmin(admin.ModelAdmin):
    list_display = ["prediction_type", "device", "sector", "predicted_value", "confidence_score", "model_version", "computed_at"]
    list_filter = ["prediction_type", "model_version"]
    readonly_fields = [f.name for f in AIPrediction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(RFEvent)
class RFEventAdmin(admin.ModelAdmin):
    list_display = ["event_type", "severity", "device", "sector", "confidence", "detected_at", "resolved_at"]
    list_filter = ["event_type", "severity"]
    readonly_fields = [
        "device", "sector", "event_type", "severity", "confidence", "details", "detected_at"
    ]

    def has_add_permission(self, request):
        return False
