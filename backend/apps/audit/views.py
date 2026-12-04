from rest_framework import serializers
from rest_framework.generics import ListAPIView

from apps.audit.models import AuditLog
from apps.rbac.constants import Perm


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "action", "actor", "entity_type", "entity_id", "metadata", "created_at"]


class AuditLogListView(ListAPIView):
    serializer_class = AuditLogSerializer
    required_permissions = {"GET": Perm.AUDIT_VIEW}

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditLog.objects.none()
        qs = AuditLog.objects.filter(org=self.request.org)
        p = self.request.query_params
        if p.get("action"):
            qs = qs.filter(action=p["action"])
        if p.get("actor"):
            qs = qs.filter(actor__email__iexact=p["actor"])
        return qs
