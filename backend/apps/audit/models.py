from django.conf import settings
from django.db import models

from apps.core.models import AppendOnlyMixin, BaseModel


class AuditLog(AppendOnlyMixin, BaseModel):
    org = models.ForeignKey("tenancy.Organisation", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=60, blank=True)
    entity_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["org", "created_at"])]
        ordering = ["-created_at"]


def record(*, org, actor, action, entity=None, metadata=None, request=None):
    """Append an audit row. `entity` is any model instance with a pk."""
    ip = None
    if request is not None:
        from apps.core.net import client_ip

        ip = client_ip(request) or None
    return AuditLog.objects.create(
        org=org,
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        entity_type=type(entity).__name__ if entity is not None else "",
        entity_id=str(entity.pk) if entity is not None else "",
        metadata=metadata or {},
        ip=ip,
    )
