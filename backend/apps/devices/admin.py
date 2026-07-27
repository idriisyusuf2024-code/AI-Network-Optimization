from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.devices.models import Device


@admin.register(Device)
class DeviceAdmin(GISModelAdmin):
    list_display = ["name", "hardware_model", "status", "sector", "ip_address", "updated_at"]
    list_filter = ["status", "hardware_model", "role"]
    search_fields = ["name", "mac_address", "ip_address", "external_aircontrol_id"]
    readonly_fields = ["raw_aircontrol_payload", "created_at", "updated_at"]
