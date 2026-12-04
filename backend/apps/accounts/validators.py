import re

from django.core.exceptions import ValidationError


class ContainsUserDetailsValidator:
    """
    Rejects a password that CONTAINS the person's email name or any word of their name.
    Django's UserAttributeSimilarityValidator only catches near-identical strings, so something like
    "jordan.rivera-2026!" for jordan.rivera@example.com would otherwise slip through.
    """

    MIN_PART_LENGTH = 4  # ignore very short fragments ("ok", "al") to avoid false rejections

    def _parts(self, user):
        email_name = ((getattr(user, "email", "") or "").split("@")[0]).lower()
        full_name = (getattr(user, "full_name", "") or "").lower()
        parts = {email_name, *re.split(r"[^a-z0-9]+", email_name), *re.split(r"[^a-z0-9]+", full_name)}
        return {p for p in parts if len(p) >= self.MIN_PART_LENGTH}

    def validate(self, password, user=None):
        if user is None:
            return
        lowered = password.lower()
        if any(part in lowered for part in self._parts(user)):
            raise ValidationError(
                "The password must not contain your name or the first part of your email address.",
                code="password_contains_user_details",
            )

    def get_help_text(self):
        return "Your password must not contain your name or the first part of your email address."
