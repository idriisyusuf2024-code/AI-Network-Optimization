from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.customers.models import Subscriber


@admin.register(Subscriber)
class SubscriberAdmin(GISModelAdmin):
    list_display = ["account_number", "full_name", "status", "sector", "plan_name", "updated_at"]
    list_filter = ["status"]
    search_fields = ["account_number", "full_name", "email", "phone_number"]
