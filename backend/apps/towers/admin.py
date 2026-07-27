from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.towers.models import Sector, TowerSite


class SectorInline(admin.TabularInline):
    model = Sector
    extra = 0


@admin.register(TowerSite)
class TowerSiteAdmin(GISModelAdmin):
    list_display = ["code", "name", "status", "elevation_meters", "updated_at"]
    list_filter = ["status"]
    search_fields = ["code", "name", "address"]
    inlines = [SectorInline]


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ["tower_site", "name", "frequency_band", "azimuth_degrees", "status"]
    list_filter = ["status", "frequency_band"]
    search_fields = ["name", "tower_site__name", "tower_site__code"]
