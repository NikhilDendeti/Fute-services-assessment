from django.db import models

from apps.core.models import TenantModel


class Alert(TenantModel):
    """In-app notification for ONE recipient, created in the same transaction as the action that caused it."""

    class Kind(models.TextChoices):
        IMPACT = "impact", "A change affecting your department was approved"
        REVIEW_NEEDED = "review_needed", "Changes are waiting for your review"
        DECISION = "decision", "A change you submitted was decided"

    recipient = models.ForeignKey("rbac.Membership", on_delete=models.CASCADE, related_name="alerts")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.IMPACT)
    title = models.CharField(max_length=200, blank=True)  # empty for legacy "impact" alerts (the change label is used)
    change = models.ForeignKey("changes.Change", null=True, blank=True, on_delete=models.CASCADE, related_name="alerts")
    comparison = models.ForeignKey("changes.Comparison", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="alerts")
    impact = models.ForeignKey("changes.ChangeImpact", null=True, blank=True, on_delete=models.CASCADE,
                               related_name="alerts")
    message = models.CharField(max_length=600)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["recipient", "read_at"])]
        ordering = ["-created_at"]
