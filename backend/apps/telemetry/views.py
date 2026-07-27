from django_filters import rest_framework as filters
from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.rbac import IsNOCOrAbove
from apps.audit.services import log_action
from apps.telemetry.models import TelemetryReading
from apps.telemetry.serializers import TelemetryReadingSerializer
from apps.telemetry.tasks import collect_via_aircontrol_task


class TelemetryCursorPagination(CursorPagination):
    """Cursor (not page-number) pagination — this table is sized for
    millions of rows, and OFFSET-based pagination degrades badly at depth.
    """

    page_size = 50
    ordering = "-collected_at"


class TelemetryReadingFilter(filters.FilterSet):
    collected_after = filters.IsoDateTimeFilter(field_name="collected_at", lookup_expr="gte")
    collected_before = filters.IsoDateTimeFilter(field_name="collected_at", lookup_expr="lte")
    sector = filters.NumberFilter(field_name="device__sector_id")

    class Meta:
        model = TelemetryReading
        fields = ["device", "source", "status"]


class TelemetryReadingListView(generics.ListAPIView):
    """Read-only — telemetry is machine-collected, never POSTed by users."""

    queryset = TelemetryReading.objects.select_related("device").all()
    serializer_class = TelemetryReadingSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = TelemetryCursorPagination
    filterset_class = TelemetryReadingFilter


class TelemetryCollectView(APIView):
    """Manual trigger, same pattern as POST /api/v1/devices/sync/."""

    permission_classes = [IsNOCOrAbove]

    def post(self, request):
        async_result = collect_via_aircontrol_task.delay()
        log_action(
            actor=request.user,
            action="telemetry.collect_triggered",
            resource_type="TelemetryReading",
            resource_id="",
            request=request,
        )
        return Response({"task_id": async_result.id}, status=status.HTTP_202_ACCEPTED)
