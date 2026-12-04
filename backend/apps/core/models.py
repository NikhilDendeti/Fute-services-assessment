import uuid

from django.db import models


class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class OrgScopedQuerySet(models.QuerySet):
    def for_org(self, org):
        """Every tenant query must go through this so the org filter cannot be forgotten."""
        return self.filter(org=org)


class TenantModel(BaseModel):
    """Abstract base for every table owned by an organisation."""

    org = models.ForeignKey("tenancy.Organisation", on_delete=models.PROTECT, related_name="+")

    objects = OrgScopedQuerySet.as_manager()

    class Meta:
        abstract = True


class AppendOnlyMixin:
    """Blocks updates and deletes of existing rows (history tables, immutable versions)."""

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError(f"{type(self).__name__} rows are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError(f"{type(self).__name__} rows cannot be deleted.")
