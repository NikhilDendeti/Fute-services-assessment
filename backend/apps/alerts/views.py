from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.alerts.models import Alert
from apps.api.mixins import get_scoped_or_404
from apps.rbac.constants import Perm


class AlertSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    href = serializers.SerializerMethodField()
    project_code = serializers.SerializerMethodField()

    class Meta:
        model = Alert
        fields = ["id", "kind", "title", "href", "change", "comparison", "project_code", "message", "read_at",
                  "created_at"]

    def get_title(self, obj):
        return obj.title or (obj.change.field_label if obj.change_id else "Update")

    def get_href(self, obj):
        """Where clicking the alert should go. Review alerts open the review queue for that comparison."""
        if obj.kind == Alert.Kind.REVIEW_NEEDED and obj.comparison_id:
            return f"/review?comparison={obj.comparison_id}"
        return f"/changes/{obj.change_id}" if obj.change_id else "/dashboard"

    def get_project_code(self, obj):
        if obj.change_id:
            return obj.change.project.code
        return obj.comparison.project.code if obj.comparison_id else ""


class AlertViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Alerts are private to the recipient (their own Membership), on top of org scoping."""

    serializer_class = AlertSerializer
    required_permissions = {k: Perm.ALERT_VIEW for k in ("list", "unread_count", "read", "read_all")}

    def _mine(self):
        return Alert.objects.for_org(self.request.org).filter(recipient=self.request.membership)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Alert.objects.none()
        qs = self._mine().select_related("change__project", "comparison__project")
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
