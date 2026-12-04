from django.db import models

from apps.core.models import TenantModel


class Alert(TenantModel):
    """In-app alert, fanned out per recipient when a change is approved."""

    recipient = models.ForeignKey("rbac.Membership", on_delete=models.CASCADE, related_name="alerts")
    change = models.ForeignKey("changes.Change", on_delete=models.CASCADE, related_name="alerts")
    impact = models.ForeignKey("changes.ChangeImpact", on_delete=models.CASCADE, related_name="alerts")
    message = models.CharField(max_length=600)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["recipient", "read_at"])]
        ordering = ["-created_at"]
