from rest_framework import viewsets

from apps.accounts.rbac import ReadOnlyOrWriteCapable
from apps.audit.services import log_action
from apps.customers.models import Subscriber
from apps.customers.serializers import SubscriberSerializer


class SubscriberViewSet(viewsets.ModelViewSet):
    queryset = Subscriber.objects.select_related("sector", "device").all()
    serializer_class = SubscriberSerializer
    permission_classes = [ReadOnlyOrWriteCapable]
    filterset_fields = ["status", "sector"]
    search_fields = ["account_number", "full_name", "email", "phone_number", "service_address"]
    ordering_fields = ["full_name", "created_at"]

    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="subscriber.created",
            resource_type="Subscriber",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(
            actor=self.request.user,
            action="subscriber.updated",
            resource_type="Subscriber",
            resource_id=str(instance.pk),
            request=self.request,
        )

    def perform_destroy(self, instance):
        resource_id = str(instance.pk)
        instance.delete()
        log_action(
            actor=self.request.user,
            action="subscriber.deleted",
            resource_type="Subscriber",
            resource_id=resource_id,
            request=self.request,
        )
