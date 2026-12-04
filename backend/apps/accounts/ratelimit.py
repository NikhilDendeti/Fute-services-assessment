"""
Brute-force protection for login. State lives in the database (not process memory), so it is shared by every
gunicorn worker and survives restarts. The per-EMAIL counter does not depend on client IPs at all, so it cannot
be bypassed by spoofing X-Forwarded-For. A per-IP counter backs it up against password spraying across many
emails, but only where the IP is trustworthy (see apps/core/net.py).

Counting is by the submitted email string whether or not the account exists, so responses never reveal
which emails are registered.
"""
import hashlib
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import LoginAttempt
from apps.api.errors import ServiceError
from apps.core.net import client_ip, ip_is_meaningful


def _email_key(email):
    return "email:" + hashlib.sha256(email.strip().lower().encode()).hexdigest()


def _keys(request, email):
    keys = [(_email_key(email), settings.LOGIN_MAX_FAILURES_PER_EMAIL)]
    if ip_is_meaningful():
        ip = client_ip(request)
        if ip:
            keys.append((f"ip:{ip}"[:80], settings.LOGIN_MAX_FAILURES_PER_IP))
    return keys


def _window():
    return timedelta(seconds=settings.LOGIN_LOCKOUT_SECONDS)


def ensure_allowed(request, email):
    """Raise 429 if this email (or client IP) is currently locked out."""
    now = timezone.now()
    for key, limit in _keys(request, email):
        row = LoginAttempt.objects.filter(key=key).first()
        if row and now - row.window_started <= _window() and row.failures >= limit:
            retry = int((row.window_started + _window() - now).total_seconds()) + 1
            raise ServiceError(
                "too_many_attempts",
                f"Too many failed sign-in attempts. Try again in {max(1, retry // 60 + (1 if retry % 60 else 0))} minute(s).",
                429,
                {"retry_after_seconds": retry},
            )


def record_failure(request, email):
    """Count a failed sign-in. Returns the email's failure count in the current window (first key is the email)."""
    now = timezone.now()
    email_failures = 0
    for index, (key, _limit) in enumerate(_keys(request, email)):
        with transaction.atomic():
            row, _ = LoginAttempt.objects.select_for_update().get_or_create(
                key=key, defaults={"failures": 0, "window_started": now}
            )
            if now - row.window_started > _window():  # previous window expired: start over
                row.failures, row.window_started = 0, now
            row.failures += 1
            row.save(update_fields=["failures", "window_started"])
            if index == 0:
                email_failures = row.failures
    LoginAttempt.objects.filter(window_started__lt=now - _window() * 4).delete()  # opportunistic cleanup
    return email_failures


def clear(email):
    """A successful sign-in resets that account's counter (the IP counter is left to expire on its own)."""
    LoginAttempt.objects.filter(key=_email_key(email)).delete()
