from django.conf import settings
from django.db import models

from apps.core.models import AppendOnlyMixin, TenantModel


class Project(TenantModel):
    class Status(models.TextChoices):
        ACTIVE = "active"
        ARCHIVED = "archived"

    code = models.CharField(max_length=50)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "code"], name="uniq_project_org_code")]
        ordering = ["code"]


class DocumentVersion(AppendOnlyMixin, TenantModel):
    """Immutable: a new upload always creates a new version, nothing is overwritten."""

    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="versions")
    version_number = models.PositiveIntegerField()
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    content_text = models.TextField()
    content_sha256 = models.CharField(max_length=64)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["project", "version_number"], name="uniq_version_project_number")]
        indexes = [models.Index(fields=["org", "project"])]
        ordering = ["version_number"]


class VersionFact(TenantModel):
    """Rule-based 'Key: value' facts extracted at upload time (baseline state + AI cross-check)."""

    version = models.ForeignKey(DocumentVersion, on_delete=models.CASCADE, related_name="facts")
    key = models.CharField(max_length=100)
    label = models.CharField(max_length=150)
    value = models.CharField(max_length=500)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["version", "key"], name="uniq_fact_version_key")]
