from apps.rbac.constants import ALL_PERMISSIONS, SYSTEM_ROLES
from apps.rbac.models import Permission, Role, RolePermission


def seed_rbac():
    """Idempotently create permissions and system roles; re-running re-syncs role permissions."""
    perms = {}
    for code, description in ALL_PERMISSIONS.items():
        perm, _ = Permission.objects.update_or_create(code=code, defaults={"description": description})
        perms[code] = perm
    for key, spec in SYSTEM_ROLES.items():
        role, _ = Role.objects.update_or_create(org=None, key=key, defaults={"name": spec["name"], "is_system": True})
        wanted = {perms[c].pk for c in spec["permissions"]}
        RolePermission.objects.filter(role=role).exclude(permission_id__in=wanted).delete()
        existing = set(RolePermission.objects.filter(role=role).values_list("permission_id", flat=True))
        RolePermission.objects.bulk_create([RolePermission(role=role, permission_id=p) for p in wanted - existing])
    return len(perms), len(SYSTEM_ROLES)
