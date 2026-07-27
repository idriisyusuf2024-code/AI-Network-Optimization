from rest_framework import viewsets

from apps.accounts.rbac import ReadOnlyOrWriteCapable
from apps.audit.services import log_action
from apps.towers.models import Sector, TowerSite
from apps.towers.serializers import SectorSerializer, TowerSiteSerializer


class TowerSiteViewSet(viewsets.ModelViewSet):
    queryset = TowerSite.objects.all()
    serializer_class = TowerSiteSerializer
    permission_classes = [ReadOnlyOrWriteCapable]
    filterset_fields = ["status"]
    search_fields = ["name", "code", "address"]
    ordering_fields = ["name", "created_at"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="tower.created",
            resource_type="TowerSite",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="tower.updated",
            resource_type="TowerSite",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_destroy(self, instance):
        resource_id = str(instance.pk)
        instance.delete()
        log_action(
            actor=self.request.user,
            action="tower.deleted",
            resource_type="TowerSite",
            resource_id=resource_id,
            request=self.request,
        )


class SectorViewSet(viewsets.ModelViewSet):
    queryset = Sector.objects.select_related("tower_site").all()
    serializer_class = SectorSerializer
    permission_classes = [ReadOnlyOrWriteCapable]
    filterset_fields = ["tower_site", "status", "frequency_band"]
    search_fields = ["name", "tower_site__name", "tower_site__code"]
    ordering_fields = ["name", "created_at"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="sector.created",
            resource_type="Sector",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="sector.updated",
            resource_type="Sector",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_destroy(self, instance):
        resource_id = str(instance.pk)
        instance.delete()
        log_action(
            actor=self.request.user,
            action="sector.deleted",
            resource_type="Sector",
            resource_id=resource_id,
            request=self.request,
        )
