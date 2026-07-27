from __future__ import annotations

from apps.audit.models import AuditLog


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_action(
    *,
    actor=None,
    action: str,
    resource_type: str,
    resource_id: str = "",
    request=None,
    changes: dict | None = None,
) -> AuditLog:
    """Single entry point for writing audit trail entries. Called from
    service/view layers across every app on auth events and sensitive
    CRUD operations.
    """
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        changes=changes or {},
        ip_address=get_client_ip(request),
    )
