from django import forms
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


class SectorAdminForm(forms.ModelForm):
    """`ssh_password` uses a masked widget and never pre-fills with the
    decrypted value — same reason a login form never echoes a password
    back. Leaving it blank on save keeps whatever was already stored
    (doesn't overwrite with an empty string), so re-saving a sector
    without retyping the password doesn't accidentally clear it.
    """

    ssh_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text=Sector._meta.get_field("ssh_password").help_text,
    )

    class Meta:
        model = Sector
        fields = "__all__"

    def clean_ssh_password(self):
        new_value = self.cleaned_data["ssh_password"]
        if not new_value and self.instance.pk:
            return self.instance.ssh_password
        return new_value


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    form = SectorAdminForm
    list_display = ["tower_site", "name", "frequency_band", "azimuth_degrees", "status", "has_ssh_override"]
    list_filter = ["status", "frequency_band"]
    search_fields = ["name", "tower_site__name", "tower_site__code"]

    @admin.display(boolean=True, description="SSH override")
    def has_ssh_override(self, obj):
        return bool(obj.ssh_username or obj.ssh_password)
