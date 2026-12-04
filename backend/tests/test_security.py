"""Hardening: login lockout (not bypassable via spoofed headers), hidden admin/docs, trusted-proxy handling."""
from datetime import timedelta

import pytest
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import LoginAttempt
from apps.core.net import client_ip
from tests.conftest import API, PASSWORD

EMAIL = "designer@alpha.test"


def _login(client, password="wrong-password", email=EMAIL, **headers):
    return client.post(f"{API}/auth/login", {"email": email, "password": password}, format="json", **headers)


def test_lockout_after_repeated_failures(world, settings):
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 5
    c = APIClient()
    assert [_login(c).status_code for _ in range(5)] == [401] * 5
    locked = _login(c)
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "too_many_attempts"
    assert locked.json()["error"]["details"]["retry_after_seconds"] > 0
    # even the CORRECT password is refused while locked out
    assert _login(c, password=PASSWORD).status_code == 429


def test_spoofed_forwarded_for_cannot_bypass_the_lockout(world, settings):
    """Regression: the old IP-based throttle trusted X-Forwarded-For, so rotating it defeated the limit."""
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 3
    c = APIClient()
    codes = [_login(c, HTTP_X_FORWARDED_FOR=f"10.0.0.{i}").status_code for i in range(6)]
    assert codes == [401, 401, 401, 429, 429, 429]


def test_unknown_emails_get_the_same_treatment(world, settings):
    """No account enumeration: unknown addresses are counted and locked exactly like real ones."""
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 2
    c = APIClient()
    codes = [_login(c, email="nobody@nowhere.test").status_code for _ in range(4)]
    assert codes == [401, 401, 429, 429]


def test_successful_login_resets_the_counter(world, settings):
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 5
    c = APIClient()
    for _ in range(3):
        _login(c)
    assert _login(c, password=PASSWORD).status_code == 200
    assert not LoginAttempt.objects.filter(key__startswith="email:").exists()
    assert [_login(APIClient()).status_code for _ in range(5)] == [401] * 5  # fresh allowance


def test_lockout_expires_after_the_window(world, settings):
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 2
    settings.LOGIN_LOCKOUT_SECONDS = 900
    c = APIClient()
    for _ in range(2):
        _login(c)
    assert _login(c).status_code == 429
    LoginAttempt.objects.update(window_started=timezone.now() - timedelta(seconds=901))
    assert _login(c, password=PASSWORD).status_code == 200


def test_lockout_is_per_account_not_global(world, settings):
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 2
    c = APIClient()
    for _ in range(3):
        _login(c)
    assert _login(c).status_code == 429
    assert _login(APIClient(), password=PASSWORD, email="reviewer@alpha.test").status_code == 200


def test_admin_and_api_docs_are_not_exposed_by_default(db):
    c = APIClient()
    assert c.get("/admin/login/").status_code == 404
    assert c.get(f"{API}/docs").status_code == 404
    assert c.get(f"{API}/schema").status_code == 404
    assert c.get(f"{API}/health").status_code == 200  # the health check stays public


@pytest.mark.parametrize(
    "count,xff,expected",
    [
        (0, "1.2.3.4", "9.9.9.9"),                     # untrusted: ignore the header entirely
        (1, "6.6.6.6, 1.2.3.4", "1.2.3.4"),            # one proxy: rightmost entry is the client; spoofed prefix ignored
        (2, "6.6.6.6, 1.2.3.4, 7.7.7.7", "1.2.3.4"),   # two proxies: second from the right
        (3, "1.2.3.4", "9.9.9.9"),                     # fewer hops than trusted proxies: fall back to the socket address
    ],
)
def test_client_ip_only_trusts_the_configured_proxy_count(settings, count, xff, expected):
    settings.TRUSTED_PROXY_COUNT = count
    request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR=xff, REMOTE_ADDR="9.9.9.9")
    assert client_ip(request) == expected
