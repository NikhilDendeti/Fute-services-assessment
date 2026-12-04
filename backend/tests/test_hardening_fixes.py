"""Regression tests for issues found while testing the live deployment."""
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.changes.ai.schema import PROMPT_VERSION, SYSTEM_PROMPT
from tests.conftest import API, PASSWORD, client_for


def _admin(world):
    from apps.rbac.models import Membership, Role
    from apps.tenancy.models import Organisation

    user = User.objects.create_user("admin@alpha.test", PASSWORD)
    Membership.objects.create(user=user, org=Organisation.objects.get(slug="alpha"),
                              role=Role.objects.get(org__isnull=True, key="org_admin"))
    return client_for("admin@alpha.test")


def _audit(admin):
    return admin.get(f"{API}/audit-logs?page_size=100").json()["results"]


# --- 1. weak password must be a clear 400, never a 500 -------------------------------------------------

def test_weak_password_on_new_member_is_a_400_with_a_reason(world):
    admin = _admin(world)
    before = User.objects.count()
    res = admin.post(f"{API}/org/members", {"email": "weak@alpha.test", "role": "marketing", "password": "123"},
                     format="json")
    assert res.status_code == 400
    body = res.json()["error"]
    assert body["code"] == "validation_error" and body["details"]["password"]  # human-readable reasons
    assert User.objects.count() == before  # nothing was created


def _add(admin, email, password, name=""):
    return admin.post(f"{API}/org/members", {"email": email, "full_name": name, "role": "marketing", "password": password},
                      format="json")


def test_password_policy_rejects_all_digit_short_and_similar_passwords(world):
    """Regression for the live probe: a 12-digit numeric password used to be accepted."""
    admin = _admin(world)
    before = User.objects.count()
    cases = {
        "numeric only": ("probe1@alpha.test", "987654321098", ""),
        "too short (9)": ("probe2@alpha.test", "Xk7-pQ2mZ", ""),
        "contains the email": ("jordan.rivera@alpha.test", "jordan.rivera-2026!", ""),
        "contains the name": ("probe4@alpha.test", "Priya Sharma 2026!", "Priya Sharma"),
    }
    for label, (email, password, name) in cases.items():
        res = _add(admin, email, password, name)
        assert res.status_code == 400, label
        assert res.json()["error"]["details"]["password"], label
    assert User.objects.count() == before  # none of them created an account


def test_a_strong_unrelated_password_is_accepted(world):
    admin = _add(_admin(world), "fine@alpha.test", "Tq9-vLw4-Hn2x!", "Fiona Fine")
    assert admin.status_code == 201


def test_strong_password_still_creates_the_member(world):
    admin = _admin(world)
    res = admin.post(f"{API}/org/members", {"email": "ok@alpha.test", "role": "marketing", "password": "Zq7-long-enough-pass"},
                     format="json")
    assert res.status_code == 201 and User.objects.filter(email="ok@alpha.test").exists()


# --- 2. sign-ins are visible to the org's admins -------------------------------------------------------

def test_successful_and_failed_sign_ins_appear_in_the_orgs_audit_log(world):
    admin = _admin(world)
    client_for("designer@alpha.test")  # successful login (test client login does not hit the API view)
    api = APIClient()
    api.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": PASSWORD}, format="json")
    api.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": "wrong-password"}, format="json")
    entries = [(a["action"], a["metadata"].get("email")) for a in _audit(admin)]
    assert ("auth.login", "designer@alpha.test") in entries
    assert ("auth.login_failed", "designer@alpha.test") in entries


def test_a_lockout_is_recorded(world, settings):
    settings.LOGIN_MAX_FAILURES_PER_EMAIL = 3
    admin = _admin(world)
    api = APIClient()
    for _ in range(3):
        api.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": "nope"}, format="json")
    actions = [a["action"] for a in _audit(admin)]
    assert actions.count("auth.login_failed") == 3 and actions.count("auth.locked_out") == 1


def test_other_orgs_and_unknown_emails_do_not_leak_into_the_audit_log(world):
    admin = _admin(world)  # an Alpha admin
    api = APIClient()
    api.post(f"{API}/auth/login", {"email": "reviewer@beta.test", "password": "wrong-password"}, format="json")  # Beta user
    api.post(f"{API}/auth/login", {"email": "nobody@nowhere.test", "password": "wrong-password"}, format="json")  # no account
    emails = {a["metadata"].get("email") for a in _audit(admin)}
    assert "reviewer@beta.test" not in emails and "nobody@nowhere.test" not in emails
    assert AuditLog.objects.filter(action="auth.login_failed", org__isnull=True).count() == 1  # unknown email, no org


def test_sign_in_responses_are_identical_for_known_and_unknown_emails(world):
    api = APIClient()
    known = api.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": "wrong-password"}, format="json")
    unknown = api.post(f"{API}/auth/login", {"email": "nobody@nowhere.test", "password": "wrong-password"}, format="json")
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())


# --- 3. audit details name the role / member -----------------------------------------------------------

def test_role_and_member_audit_entries_name_what_changed(world):
    admin = _admin(world)
    created = admin.post(f"{API}/org/roles", {"key": "tmp-role", "name": "Temp Role", "permissions": ["project.view"]},
                         format="json")
    admin.patch(f"{API}/org/roles/{created.json()['id']}", {"name": "Temp Role 2"}, format="json")
    admin.delete(f"{API}/org/roles/{created.json()['id']}")
    admin.post(f"{API}/org/members", {"email": "named@alpha.test", "role": "sales", "password": "Zq7-long-enough-pass"},
               format="json")
    by_action = {a["action"]: a["metadata"] for a in _audit(admin)}
    assert by_action["role.created"]["role"] == "tmp-role"
    assert by_action["role.updated"]["role"] == "tmp-role"
    assert by_action["role.deleted"]["role"] == "tmp-role"
    assert by_action["member.added"] == {"member": "named@alpha.test", "role": "sales"}


# --- 4. AI instructions ----------------------------------------------------------------------------------

def test_prompt_asks_for_every_affected_department_and_cache_key_changed():
    assert PROMPT_VERSION != "v1"  # old cached comparisons must not be reused with the new instructions
    for needle in ("EVERY department", "marketing:", "sales:", "design:"):
        assert needle in SYSTEM_PROMPT
