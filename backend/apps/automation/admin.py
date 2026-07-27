from django.contrib import admin

from apps.automation.models import AutomationJob


@admin.register(AutomationJob)
class AutomationJobAdmin(admin.ModelAdmin):
    list_display = [
        "recommendation",
        "execution_mode",
        "status",
        "dry_run",
        "scheduled_for",
        "executed_at",
        "created_at",
    ]
    list_filter = ["execution_mode", "status", "dry_run"]
    readonly_fields = [
        "recommendation",
        "execution_mode",
        "dry_run",
        "scheduled_for",
        "approved_by",
        "approved_at",
        "executed_at",
        "result",
        "rollback_of",
        "created_at",
        "updated_at",
    ]

    def has_add_permission(self, request):
        return False
