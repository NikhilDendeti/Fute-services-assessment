"""
Single DRF permission class that does three things for every request:
  1. requires an authenticated user,
  2. resolves the organisation + active Membership (org is NEVER taken from client input
     except via X-Org-Slug, which is validated against the user's memberships),
  3. checks the view's required permission code.

Deny-by-default: a view must declare `required_permissions` (or `get_required_permission`).
A value of None means "membership only".
"""
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from apps.api.errors import ServiceError
from apps.rbac.models import Membership


def resolve_membership(request):
    qs = Membership.objects.select_related("org", "role", "department").filter(
        user=request.user, is_active=True, org__is_active=True
    )
    slug = request.headers.get("X-Org-Slug")
    if slug:
        membership = qs.filter(org__slug=slug).first()
        if membership is None:
            raise PermissionDenied("You are not a member of this organisation.")
        return membership
    memberships = list(qs[:2])
    if not memberships:
        raise PermissionDenied("You do not belong to any active organisation.")
    if len(memberships) > 1:
        raise ServiceError("org_required", "Send the X-Org-Slug header to choose an organisation.", 400)
    return memberships[0]


class HasOrgPermission(BasePermission):
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        membership = resolve_membership(request)
        request.membership = membership
        request.org = membership.org

        if hasattr(view, "get_required_permission"):
            required = view.get_required_permission(request)
        else:
            mapping = getattr(view, "required_permissions", None)
            if mapping is None:
                return False  # deny by default
            key = getattr(view, "action", None) or request.method
            if key not in mapping:
                return False
            required = mapping[key]

        return required is None or membership.has_perm(required)
