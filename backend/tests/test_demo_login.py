"""One-click demo sign-in: off by default, server-held password, only seeded accounts."""
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from tests.conftest import API, PASSWORD

DEMO = "Demo-Server-Pass-2026"


def _on(settings, password=PASSWORD):
    settings.DEMO_LOGIN_ENABLED = True
    settings.DEMO_PASSWORD = password


def test_it_is_off_by_default(world):
    api = APIClient()
    assert api.get(f"{API}/auth/demo-accounts").json() == {"enabled": False, "accounts": []}
    assert api.post(f"{API}/auth/demo-login", {"email": "designer@alpha.test"}, format="json").status_code == 404


def test_the_switch_alone_is_not_enough_without_a_demo_password(world, settings):
    settings.DEMO_LOGIN_ENABLED, settings.DEMO_PASSWORD = True, ""
    assert APIClient().get(f"{API}/auth/demo-accounts").json()["enabled"] is False


def test_lists_the_seeded_accounts_and_never_a_password(world, settings):
    _on(settings)
    res = APIClient().get(f"{API}/auth/demo-accounts")
    body = res.json()
    assert body["enabled"] is True
    emails = [a["email"] for a in body["accounts"]]
    assert {"designer@alpha.test", "reviewer@alpha.test", "marketing@alpha.test", "orgadmin@alpha.test",
            "reviewer@beta.test"} <= set(emails)
    assert PASSWORD not in res.content.decode()


def test_one_click_signs_in_and_is_audited(world, settings):
    _on(settings)
    api = APIClient()
    res = api.post(f"{API}/auth/demo-login", {"email": "Designer@Alpha.test"}, format="json")
    assert res.status_code == 200 and res.json()["user"]["email"] == "designer@alpha.test"
    assert api.get(f"{API}/me").status_code == 200  # a real session was created
    assert AuditLog.objects.filter(action="auth.demo_login", metadata__email="designer@alpha.test").exists()


def test_only_listed_accounts_can_be_opened(world, settings):
    from apps.accounts.models import User

    _on(settings)
    User.objects.create_user("stranger@example.com", PASSWORD)  # a real user with the same password, not a demo account
    for email in ("stranger@example.com", "nobody@nowhere.test", ""):
        assert APIClient().post(f"{API}/auth/demo-login", {"email": email}, format="json").status_code == 404


def test_a_changed_password_falls_back_to_the_normal_login(world, settings):
    _on(settings, DEMO)  # the server's demo password no longer matches the seeded users
    res = APIClient().post(f"{API}/auth/demo-login", {"email": "designer@alpha.test"}, format="json")
    assert res.status_code == 409 and res.json()["error"]["code"] == "demo_unavailable"
