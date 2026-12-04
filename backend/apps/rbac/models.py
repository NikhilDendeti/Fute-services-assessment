from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Permission(models.Model):
    code = models.CharField(max_length=64, unique=True)
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.code


class Role(BaseModel):
    """org NULL = immutable system role; otherwise an org-specific custom role."""

    org = models.ForeignKey("tenancy.Organisation", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    key = models.SlugField()
    name = models.CharField(max_length=100)
    is_system = models.BooleanField(default=False)
    permissions = models.ManyToManyField(Permission, through="RolePermission", related_name="roles")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["org", "key"], name="uniq_role_org_key"),
            models.UniqueConstraint(fields=["key"], condition=models.Q(org__isnull=True), name="uniq_system_role_key"),
        ]

    def __str__(self):
        return self.key


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["role", "permission"], name="uniq_role_permission")]


class Membership(BaseModel):
    """A user's role (and department) inside one organisation. A user may have many."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    org = models.ForeignKey("tenancy.Organisation", on_delete=models.CASCADE, related_name="memberships")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="memberships")
    department = models.ForeignKey("tenancy.Department", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "org"], name="uniq_membership_user_org")]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.role_id and self.role.org_id not in (None, self.org_id):
            raise ValidationError("Role belongs to a different organisation.")
        if self.department_id and self.department.org_id != self.org_id:
            raise ValidationError("Department belongs to a different organisation.")

    def permission_codes(self):
        """Loaded once per membership instance (i.e. once per request)."""
        if not hasattr(self, "_perm_cache"):
            self._perm_cache = set(self.role.permissions.values_list("code", flat=True))
        return self._perm_cache

    def has_perm(self, code):
        return code in self.permission_codes()

    def __str__(self):
        return f"{self.user_id}@{self.org_id}:{self.role_id}"
