from rest_framework_gis.fields import GeometryField
from rest_framework_gis.serializers import GeoFeatureModelSerializer

__all__ = ["BaseGeoFeatureSerializer"]


class BaseGeoFeatureSerializer(GeoFeatureModelSerializer):
    """Shared base for any model exposing a PostGIS geometry field as a
    GeoJSON Feature, ready to be dropped straight onto a Leaflet map.
    Used by `towers.TowerSite` today; coverage polygons and interference
    heat maps (Phase 5) build on the same base.

    `GeoFeatureModelSerializer` doesn't override `serializer_field_mapping`,
    so DRF's auto field-building has no idea what to do with a PostGIS
    geometry model field and silently falls back to the generic, opaque
    `ModelField` — which accepts a GeoJSON dict on input but never converts
    it to a `GEOSGeometry`, so `Model.objects.create()` blows up. Swap in a
    real `GeometryField` for whichever field `Meta.geo_field` names.
    """

    def get_fields(self):
        fields = super().get_fields()
        geo_field_name = getattr(self.Meta, "geo_field", None)
        if geo_field_name and geo_field_name in fields:
            model_field = self.Meta.model._meta.get_field(geo_field_name)
            fields[geo_field_name] = GeometryField(
                required=not model_field.blank, allow_null=model_field.null
            )
        return fields
