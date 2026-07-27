from rest_framework import viewsets

from apps.accounts.rbac import IsExecutiveOrAbove
from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only audit trail. Restricted to Super Admin, Administrator and
    Executive — the only roles with a legitimate need to see who did what.
    """

    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsExecutiveOrAbove]
    filterset_fields = ["action", "resource_type", "actor"]
    search_fields = ["resource_type", "resource_id", "action"]
    ordering_fields = ["created_at"]
