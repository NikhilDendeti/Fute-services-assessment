from django.conf import settings
from django.db import models

from apps.core.models import AppendOnlyMixin, TenantModel


class Comparison(TenantModel):
    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    project = models.ForeignKey("projects.Project", on_delete=models.PROTECT, related_name="comparisons")
    from_version = models.ForeignKey("projects.DocumentVersion", on_delete=models.PROTECT, related_name="+")
    to_version = models.ForeignKey("projects.DocumentVersion", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    error_code = models.CharField(max_length=40, blank=True)
    error_message = models.TextField(blank=True)
    input_hash = models.CharField(max_length=64, blank=True)
    prompt_version = models.CharField(max_length=20, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    attempt_count = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    has_warnings = models.BooleanField(default=False)  # a guardrail flagged something a reviewer should read

    class Meta:
        constraints = [models.UniqueConstraint(fields=["from_version", "to_version"], name="uniq_comparison_pair")]
        indexes = [models.Index(fields=["org", "project"])]
        ordering = ["-created_at"]


class AIRun(TenantModel):
    """One row per AI call: used for cost tracking, quotas and diagnosing timeouts/invalid output."""

    class Status(models.TextChoices):
        RUNNING = "running"
        SUCCESS = "success"
        TIMEOUT = "timeout"
        PROVIDER_ERROR = "provider_error"
        INVALID_OUTPUT = "invalid_output"

    comparison = models.ForeignKey(Comparison, on_delete=models.CASCADE, related_name="runs")
    attempt_no = models.PositiveSmallIntegerField()
    model = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    tokens_in = models.PositiveIntegerField(default=0)
    tokens_out = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    error_detail = models.TextField(blank=True)
    raw_response = models.TextField(blank=True)  # truncated
    validation_notes = models.JSONField(default=list, blank=True)  # e.g. dropped/inferred changes and why
    guardrail_findings = models.JSONField(default=list, blank=True)  # what the guardrails caught on this run
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["comparison", "attempt_no"], name="uniq_airun_attempt")]
        indexes = [models.Index(fields=["org", "started_at"])]
        ordering = ["attempt_no"]


class Change(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"

    class ChangeType(models.TextChoices):
        MODIFIED = "modified"
        ADDED = "added"
        REMOVED = "removed"

    project = models.ForeignKey("projects.Project", on_delete=models.PROTECT, related_name="changes")
    comparison = models.ForeignKey(Comparison, on_delete=models.CASCADE, related_name="changes")
    field_key = models.CharField(max_length=100)
    field_label = models.CharField(max_length=150)
    change_type = models.CharField(max_length=10, choices=ChangeType.choices)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    evidence_old = models.TextField(blank=True)
    evidence_new = models.TextField(blank=True)
    evidence_verified = models.BooleanField(default=False)
    is_inferred = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["org", "status", "created_at"]),
            models.Index(fields=["org", "project", "field_key"]),
        ]
        ordering = ["-created_at", "field_label"]


class ChangeImpact(TenantModel):
    class Source(models.TextChoices):
        AI = "ai"
        RULE = "rule"  # added by an organisation routing rule
        BOTH = "both"  # suggested by the AI and confirmed by a rule

    change = models.ForeignKey(Change, on_delete=models.CASCADE, related_name="impacts")
    department = models.ForeignKey("tenancy.Department", on_delete=models.PROTECT, related_name="+")
    suggested_action = models.CharField(max_length=500)
    is_inferred = models.BooleanField(default=False)
    source = models.CharField(max_length=4, choices=Source.choices, default=Source.AI)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["change", "department"], name="uniq_impact_change_dept")]


class Decision(AppendOnlyMixin, TenantModel):
    class Choice(models.TextChoices):
        APPROVE = "approve"
        REJECT = "reject"

    change = models.ForeignKey(Change, on_delete=models.CASCADE, related_name="decisions")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    decision = models.CharField(max_length=10, choices=Choice.choices)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at"]
