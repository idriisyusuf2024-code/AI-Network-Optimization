import csv

from django.http import HttpResponse
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleChoices
from apps.accounts.rbac import HasRole
from apps.audit.services import log_action
from apps.reports.models import Report, ReportStatus
from apps.reports.serializers import GenerateReportSerializer, ReportSerializer
from apps.reports.tasks import generate_report_task

# Reports matter to both operational and executive roles, so this doesn't
# fit the existing IsNOCOrAbove/IsExecutiveOrAbove shortcuts exactly.
_CanGenerateReports = HasRole(
    RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR, RoleChoices.NOC_ENGINEER, RoleChoices.EXECUTIVE
)


class ReportFilter(filters.FilterSet):
    class Meta:
        model = Report
        fields = ["report_type", "status"]


class ReportViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Report.objects.select_related("requested_by").all()
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = ReportFilter
    ordering_fields = ["created_at"]

    @action(detail=True, methods=["get"], url_path="csv")
    def export_csv(self, request, pk=None):
        report = self.get_object()
        if report.status != ReportStatus.COMPLETED:
            return Response(
                {"detail": f"Report is '{report.status}', not completed yet."}, status=status.HTTP_400_BAD_REQUEST
            )

        rows = report.data.get("rows", [])
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="report-{report.pk}.csv"'
        if rows:
            writer = csv.DictWriter(response, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return response


class GenerateReportView(APIView):
    """Manual trigger, same pattern as optimization/generate/, telemetry/collect/, analytics/recompute/."""

    permission_classes = [_CanGenerateReports]

    def post(self, request):
        serializer = GenerateReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        report = Report.objects.create(
            report_type=data["report_type"],
            period_start=data["period_start"],
            period_end=data["period_end"],
            requested_by=request.user,
        )
        generate_report_task.delay(report.pk)
        log_action(
            actor=request.user,
            action="report.generate_triggered",
            resource_type="Report",
            resource_id=str(report.pk),
            request=request,
        )
        return Response(ReportSerializer(report).data, status=status.HTTP_202_ACCEPTED)
