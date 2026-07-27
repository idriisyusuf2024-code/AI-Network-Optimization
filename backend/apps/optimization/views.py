from django_filters import rest_framework as filters
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.rbac import IsNOCOrAbove, IsRFEngineerOrAbove
from apps.audit.services import log_action
from apps.optimization.models import OptimizationRecommendation, RecommendationStatus
from apps.optimization.serializers import OptimizationRecommendationSerializer, RFSimulationSerializer
from apps.optimization.services import rf_simulation
from apps.optimization.services.rf_simulation import SectorNotConfiguredForSimulationError
from apps.optimization.tasks import generate_recommendations_task
from apps.towers.models import Sector


class OptimizationRecommendationFilter(filters.FilterSet):
    class Meta:
        model = OptimizationRecommendation
        fields = ["recommendation_type", "status", "risk_level", "sector"]


class OptimizationRecommendationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = OptimizationRecommendation.objects.select_related("sector", "related_sector", "simulation").all()
    serializer_class = OptimizationRecommendationSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = OptimizationRecommendationFilter
    ordering_fields = ["created_at", "confidence_score"]

    def get_permissions(self):
        if self.action in ("approve", "reject"):
            return [IsRFEngineerOrAbove()]
        return super().get_permissions()

    def _review(self, request, new_status: str, audit_action: str) -> Response:
        recommendation = self.get_object()
        if recommendation.status != RecommendationStatus.PENDING:
            return Response(
                {"detail": f"Cannot review a recommendation in status '{recommendation.status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        recommendation.status = new_status
        recommendation.reviewed_by = request.user
        recommendation.reviewed_at = timezone.now()
        recommendation.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        log_action(
            actor=request.user,
            action=audit_action,
            resource_type="OptimizationRecommendation",
            resource_id=str(recommendation.pk),
            request=request,
        )
        return Response(OptimizationRecommendationSerializer(recommendation).data)

    @action(detail=True, methods=["patch"])
    def approve(self, request, pk=None):
        return self._review(request, RecommendationStatus.APPROVED, "optimization_recommendation.approved")

    @action(detail=True, methods=["patch"])
    def reject(self, request, pk=None):
        return self._review(request, RecommendationStatus.REJECTED, "optimization_recommendation.rejected")


class GenerateRecommendationsView(APIView):
    """Manual trigger, same pattern as devices/sync/, telemetry/collect/, analytics/recompute/."""

    permission_classes = [IsNOCOrAbove]

    def post(self, request):
        async_result = generate_recommendations_task.delay()
        log_action(
            actor=request.user,
            action="optimization.generate_triggered",
            resource_type="OptimizationRecommendation",
            resource_id="",
            request=request,
        )
        return Response({"task_id": async_result.id}, status=status.HTTP_202_ACCEPTED)


class SimulateSerializer(serializers.Serializer):
    sector = serializers.PrimaryKeyRelatedField(queryset=Sector.objects.all())
    simulation_type = serializers.ChoiceField(choices=["coverage", "power_change", "channel_change", "width_change"])
    tx_power_dbm = serializers.FloatField(required=False)
    center_frequency_mhz = serializers.FloatField(required=False)
    channel_width_mhz = serializers.FloatField(required=False)


class SimulateView(APIView):
    """Ad-hoc "what-if" simulation, not tied to any recommendation —
    lets an RF engineer explore a candidate change before it's ever
    proposed as a recommendation.
    """

    permission_classes = [IsRFEngineerOrAbove]

    def post(self, request):
        serializer = SimulateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        sector = data["sector"]

        try:
            if data["simulation_type"] == "power_change":
                simulation = rf_simulation.simulate_power_change(sector, data["tx_power_dbm"])
            elif data["simulation_type"] == "channel_change":
                simulation = rf_simulation.simulate_channel_change(sector, data["center_frequency_mhz"])
            elif data["simulation_type"] == "width_change":
                simulation = rf_simulation.simulate_width_change(sector, data["channel_width_mhz"])
            else:
                simulation = rf_simulation.simulate_coverage(sector)
        except SectorNotConfiguredForSimulationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(RFSimulationSerializer(simulation).data, status=status.HTTP_201_CREATED)
