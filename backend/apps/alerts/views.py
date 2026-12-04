from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.alerts.models import Alert
from apps.api.mixins import get_scoped_or_404
from apps.rbac.constants import Perm


class AlertSerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source="change.project.code", read_only=True)
    field_label = serializers.CharField(source="change.field_label", read_only=True)

    class Meta:
        model = Alert
        fields = ["id", "change", "project_code", "field_label", "message", "read_at", "created_at"]


class AlertViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Alerts are private to the recipient (their own Membership), on top of org scoping."""

    serializer_class = AlertSerializer
    required_permissions = {k: Perm.ALERT_VIEW for k in ("list", "unread_count", "read", "read_all")}

    def _mine(self):
        return Alert.objects.for_org(self.request.org).filter(recipient=self.request.membership)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Alert.objects.none()
        qs = self._mine().select_related("change__project")
        if self.request.query_params.get("unread") in ("1", "true", "True"):
            qs = qs.filter(read_at__isnull=True)
        return qs

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"unread": self._mine().filter(read_at__isnull=True).count()})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        alert = get_scoped_or_404(Alert, request.org, pk=pk, recipient=request.membership)
        if alert.read_at is None:
            alert.read_at = timezone.now()
            alert.save(update_fields=["read_at"])
        return Response(AlertSerializer(alert).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        updated = self._mine().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"marked_read": updated})
