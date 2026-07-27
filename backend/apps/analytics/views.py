from django_filters import rest_framework as filters
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.rbac import IsNOCOrAbove, IsRFEngineerOrAbove
from apps.analytics.models import AIPrediction, HealthScore, RFEvent
from apps.analytics.serializers import AIPredictionSerializer, HealthScoreSerializer, RFEventSerializer
from apps.analytics.tasks import (
    run_congestion_capacity_forecasts_task,
    run_customer_experience_scoring_task,
    run_device_analytics_task,
)
from apps.audit.services import log_action


class HealthScoreListView(generics.ListAPIView):
    queryset = HealthScore.objects.select_related("device").all()
    serializer_class = HealthScoreSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["device"]
    ordering_fields = ["computed_at"]


class AIPredictionFilter(filters.FilterSet):
    class Meta:
        model = AIPrediction
        fields = ["prediction_type", "device", "sector"]


class AIPredictionListView(generics.ListAPIView):
    queryset = AIPrediction.objects.select_related("device", "sector").all()
    serializer_class = AIPredictionSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = AIPredictionFilter
    ordering_fields = ["computed_at"]


class RFEventFilter(filters.FilterSet):
    resolved = filters.BooleanFilter(method="filter_resolved")

    class Meta:
        model = RFEvent
        fields = ["event_type", "severity", "device", "sector"]

    def filter_resolved(self, queryset, name, value):
        if value:
            return queryset.filter(resolved_at__isnull=False)
        return queryset.filter(resolved_at__isnull=True)


class RFEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = RFEvent.objects.select_related("device", "sector").all()
    serializer_class = RFEventSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = RFEventFilter
    ordering_fields = ["detected_at"]

    def get_permissions(self):
        if self.action == "resolve":
            return [IsRFEngineerOrAbove()]
        return super().get_permissions()

    @action(detail=True, methods=["patch"])
    def resolve(self, request, pk=None):
        event = self.get_object()
        event.resolved_at = timezone.now()
        event.save(update_fields=["resolved_at"])
        log_action(
            actor=request.user,
            action="rf_event.resolved",
            resource_type="RFEvent",
            resource_id=str(event.pk),
            request=request,
        )
        return Response(RFEventSerializer(event).data)


class AnalyticsRecomputeView(APIView):
    """Manual trigger, same pattern as devices/sync/ and telemetry/collect/."""

    permission_classes = [IsNOCOrAbove]

    def post(self, request):
        device_result = run_device_analytics_task.delay()
        sector_result = run_congestion_capacity_forecasts_task.delay()
        subscriber_result = run_customer_experience_scoring_task.delay()
        log_action(
            actor=request.user,
            action="analytics.recompute_triggered",
            resource_type="AIPrediction",
            resource_id="",
            request=request,
        )
        return Response(
            {
                "device_analytics_task_id": device_result.id,
                "congestion_capacity_task_id": sector_result.id,
                "customer_experience_task_id": subscriber_result.id,
            },
            status=status.HTTP_202_ACCEPTED,
        )
