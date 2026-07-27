from django.apps import AppConfig


class GisConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.gis"
    # "gis" is already taken by django.contrib.gis in the app registry.
    label = "awnos_gis"
    verbose_name = "GIS"
