from django.contrib import admin

from apps.telemetry.models import TelemetryReading


@admin.register(TelemetryReading)
class TelemetryReadingAdmin(admin.ModelAdmin):
    list_display = ["device", "collected_at", "source", "status", "rssi_dbm", "ccq_percent", "cpu_percent"]
    list_filter = ["source", "status"]
    search_fields = ["device__name", "device__mac_address"]
    readonly_fields = [f.name for f in TelemetryReading._meta.fields]
    date_hierarchy = "collected_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
