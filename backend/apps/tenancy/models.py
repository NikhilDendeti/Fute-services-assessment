from django.db import models

from apps.core.models import BaseModel, TenantModel


class Organisation(BaseModel):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.slug


class OrganisationSettings(models.Model):
    """Per-org configuration: branding, approval policy, AI/upload limits."""

    org = models.OneToOneField(Organisation, on_delete=models.CASCADE, related_name="settings")
    display_name = models.CharField(max_length=200, blank=True)
    primary_color = models.CharField(max_length=9, default="#1f6feb")
    logo_url = models.URLField(blank=True)

    require_review_comment = models.BooleanField(default=False)
    ban_self_approval = models.BooleanField(default=True)
    required_approvals = models.PositiveSmallIntegerField(default=1)

    # IANA timezone name. Drives the "day" boundary of the daily AI limit and how times are shown in the app.
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")

    daily_ai_limit = models.PositiveIntegerField(default=50)
    max_upload_kb = models.PositiveIntegerField(default=512)
    ai_model = models.CharField(max_length=100, blank=True)  # blank = use env default


class Department(TenantModel):
    key = models.SlugField()
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "key"], name="uniq_department_org_key")]

    def __str__(self):
        return f"{self.org_id}:{self.key}"
