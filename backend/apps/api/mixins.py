from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import NotFound


class OrgScopedMixin:
    """get_queryset() ALWAYS filters by the caller's organisation (resolved from their Membership)."""

    model = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        return self.model.objects.for_org(self.request.org)


def uuid_param(value, name):
    """Validate a UUID query parameter (malformed values -> 422 instead of a database error)."""
    import uuid

    from apps.api.errors import ServiceError

    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise ServiceError("validation_error", f"'{name}' must be a valid UUID.", 422)


def get_scoped_or_404(model, org, **lookup):
    """Fetch one tenant object; objects of other organisations are indistinguishable from missing ones."""
    try:
        obj = model.objects.for_org(org).filter(**lookup).first()
    except (DjangoValidationError, ValueError, TypeError):  # e.g. malformed UUID in a JSON body
        raise NotFound()
    if obj is None:
        raise NotFound()
    return obj
