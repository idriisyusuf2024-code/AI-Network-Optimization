from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleChoices
from apps.accounts.rbac import HasRole, IsExecutiveOrAbove, IsNOCOrAbove
from apps.audit.services import log_action
from apps.dashboard import services
from apps.dashboard.ai_analysis import analyze_network_health

# NOC engineers monitor, RF engineers are who'd actually act on an
# RF-specific root cause — both belong here, unlike the NOC-only
# noc-alerts/ view this reuses data from.
_CanRunAIAnalysis = HasRole(
    RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR, RoleChoices.NOC_ENGINEER, RoleChoices.RF_ENGINEER
)


class NetworkOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(services.network_overview())


class ExecutiveSummaryView(APIView):
    permission_classes = [IsExecutiveOrAbove]

    def get(self, request):
        return Response(services.executive_summary())


class NOCAlertsView(APIView):
    permission_classes = [IsNOCOrAbove]

    def get(self, request):
        return Response(services.noc_alerts())


class AnalyzeNetworkView(APIView):
    """On-demand AI root-cause analysis over the network's current
    health/RF-event/risk signals — synchronous (the point is an
    immediate answer to "what's wrong right now", same reasoning as
    `apps.telemetry.services.ingestion.poll_device`), never a hard
    error: an unconfigured or failed Gemini call is a legitimate
    "analysis unavailable" outcome, not a 500.
    """

    permission_classes = [_CanRunAIAnalysis]

    def post(self, request):
        result = analyze_network_health()
        log_action(
            actor=request.user,
            action="dashboard.ai_analysis_triggered",
            resource_type="NetworkAnalysis",
            resource_id="",
            request=request,
        )
        if result is None:
            return Response(
                {"available": False, "detail": "AI analysis is unavailable right now — check Gemini configuration or try again."},
                status=status.HTTP_200_OK,
            )
        return Response({"available": True, **result})
