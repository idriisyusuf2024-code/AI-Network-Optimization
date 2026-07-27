from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.rbac import IsNOCOrAbove, ReadOnlyOrWriteCapable
from apps.analytics.models import HealthScore
from apps.analytics.serializers import HealthScoreSerializer
from apps.audit.services import log_action
from apps.devices.models import Device
from apps.devices.serializers import DeviceSerializer
from apps.devices.tasks import sync_aircontrol_devices_task
from apps.telemetry.models import TelemetryReading
from apps.telemetry.serializers import TelemetryReadingSerializer
from apps.telemetry.services.ingestion import poll_device


class DeviceViewSet(viewsets.ModelViewSet):
    queryset = Device.objects.select_related("sector", "sector__tower_site").all()
    serializer_class = DeviceSerializer
    permission_classes = [ReadOnlyOrWriteCapable]
    filterset_fields = ["status", "hardware_model", "role", "sector"]
    search_fields = ["name", "mac_address", "ip_address", "external_aircontrol_id"]
    ordering_fields = ["name", "status", "updated_at"]

    def get_permissions(self):
        if self.action in ("sync", "poll"):
            return [IsNOCOrAbove()]
        return super().get_permissions()

    @action(detail=False, methods=["post"])
    def sync(self, request):
        """Trigger an on-demand AirControl inventory sync (async, via Celery)."""
        async_result = sync_aircontrol_devices_task.delay()
        log_action(
            actor=request.user,
            action="device.sync_triggered",
            resource_type="Device",
            resource_id="",
            request=request,
        )
        return Response({"task_id": async_result.id}, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def poll(self, request, pk=None):
        """On-demand SNMP/SSH collection for one device right now
        (synchronous, not Celery — the point is telling the caller
        immediately whether it worked, unlike the fleet-wide `sync`).
        Optional body: `{"method": "snmp" | "ssh"}`; omit to try SNMP
        then fall back to SSH.
        """
        device = self.get_object()
        method = request.data.get("method")
        if method not in (None, "snmp", "ssh"):
            return Response({"detail": "method must be 'snmp' or 'ssh'."}, status=status.HTTP_400_BAD_REQUEST)

        reading = poll_device(device, method=method)
        log_action(
            actor=request.user,
            action="device.poll_triggered",
            resource_type="Device",
            resource_id=str(device.pk),
            request=request,
        )
        if reading is None:
            return Response(
                {
                    "collected": False,
                    "detail": "Device unreachable via SNMP/SSH — check ip_address, community/credentials, and firewall access.",
                },
                status=status.HTTP_200_OK,
            )
        return Response(TelemetryReadingSerializer(reading).data)

    @action(detail=True, methods=["get"], url_path="telemetry/latest")
    def latest_telemetry(self, request, pk=None):
        device = self.get_object()
        reading = TelemetryReading.objects.filter(device=device).order_by("-collected_at").first()
        if reading is None:
            return Response(
                {"detail": "No telemetry recorded for this device yet."}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(TelemetryReadingSerializer(reading).data)

    @action(detail=True, methods=["get"], url_path="health-score/latest")
    def latest_health_score(self, request, pk=None):
        device = self.get_object()
        health_score = HealthScore.objects.filter(device=device).order_by("-computed_at").first()
        if health_score is None:
            return Response(
                {"detail": "No health score computed for this device yet."}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(HealthScoreSerializer(health_score).data)

    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="device.created",
            resource_type="Device",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="device.updated",
            resource_type="Device",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_destroy(self, instance):
        resource_id = str(instance.pk)
        instance.delete()
        log_action(
            actor=self.request.user,
            action="device.deleted",
            resource_type="Device",
            resource_id=resource_id,
            request=self.request,
        )
