from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.rbac import IsRFEngineerOrAbove
from apps.audit.services import log_action
from apps.automation.models import AutomationJob
from apps.automation.serializers import AutomationJobSerializer, CreateJobSerializer
from apps.automation.services import executor
from apps.automation.services.executor import ExecutionSafetyError


class AutomationJobFilter(filters.FilterSet):
    class Meta:
        model = AutomationJob
        fields = ["status", "execution_mode", "dry_run", "recommendation"]


class AutomationJobViewSet(viewsets.ReadOnlyModelViewSet):
    """The job list *is* the execution history the spec asks for."""

    queryset = AutomationJob.objects.select_related("recommendation", "recommendation__sector", "approved_by").all()
    serializer_class = AutomationJobSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = AutomationJobFilter
    ordering_fields = ["created_at", "executed_at"]

    def get_permissions(self):
        if self.action in ("create_job", "approve", "execute", "rollback"):
            return [IsRFEngineerOrAbove()]
        return super().get_permissions()

    @action(detail=False, methods=["post"], url_path="create")
    def create_job(self, request):
        serializer = CreateJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            job = executor.create_job_for_recommendation(
                data["recommendation"],
                data["execution_mode"],
                scheduled_for=data.get("scheduled_for"),
                dry_run=data["dry_run"],
            )
        except ExecutionSafetyError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        log_action(
            actor=request.user,
            action="automation_job.created",
            resource_type="AutomationJob",
            resource_id=str(job.pk),
            request=request,
        )
        return Response(AutomationJobSerializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch"])
    def approve(self, request, pk=None):
        job = self.get_object()
        try:
            job = executor.approve_job(job, request.user)
        except ExecutionSafetyError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        log_action(
            actor=request.user,
            action="automation_job.approved",
            resource_type="AutomationJob",
            resource_id=str(job.pk),
            request=request,
        )
        return Response(AutomationJobSerializer(job).data)

    @action(detail=True, methods=["post"])
    def execute(self, request, pk=None):
        job = self.get_object()
        try:
            job = executor.execute_job(job)
        except ExecutionSafetyError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        log_action(
            actor=request.user,
            action="automation_job.executed",
            resource_type="AutomationJob",
            resource_id=str(job.pk),
            request=request,
        )
        return Response(AutomationJobSerializer(job).data)

    @action(detail=True, methods=["post"])
    def rollback(self, request, pk=None):
        job = self.get_object()
        reason = request.data.get("reason", "")
        try:
            rollback_job = executor.rollback_job(job, reason=reason)
        except ExecutionSafetyError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        log_action(
            actor=request.user,
            action="automation_job.rolled_back",
            resource_type="AutomationJob",
            resource_id=str(job.pk),
            request=request,
        )
        return Response(AutomationJobSerializer(rollback_job).data, status=status.HTTP_201_CREATED)
