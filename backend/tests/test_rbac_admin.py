"""Org admin: members, custom roles, privilege-escalation guard, org onboarding without code changes."""
from pathlib import Path

from rest_framework.test import APIClient

from apps.core.onboarding import onboard_org
from apps.rbac.models import Membership
from tests.conftest import API, PASSWORD, ROOT, client_for


def _admin(world):
    org_file = Path(ROOT / "config" / "orgs" / "alpha.yaml")
    from django.contrib.auth import get_user_model
    from apps.rbac.models import Role
    from apps.tenancy.models import Organisation
    user = get_user_model().objects.create_user("admin@alpha.test", PASSWORD)
    Membership.objects.create(user=user, org=Organisation.objects.get(slug="alpha"),
                              role=Role.objects.get(org__isnull=True, key="org_admin"))
    return client_for("admin@alpha.test")


def test_admin_can_add_member_and_create_custom_role(world):
    admin = _admin(world)
    perms = [p["code"] for p in admin.get(f"{API}/org/permissions").json()]
    assert "change.review" in perms

    res = admin.post(f"{API}/org/roles", {"key": "senior-sales", "name": "Senior Sales",
                                          "permissions": ["project.view", "change.view_approved", "alert.view"]},
                     format="json")
    assert res.status_code == 201, res.content

    res = admin.post(f"{API}/org/members", {"email": "new@alpha.test", "full_name": "New Sales", "password": PASSWORD,
                                            "role": "senior-sales", "department": "sales"}, format="json")
    assert res.status_code == 201, res.content
    assert client_for("new@alpha.test").get(f"{API}/projects").status_code == 200


def test_system_roles_are_immutable_and_escalation_is_blocked(world):
    admin = _admin(world)
    roles = {r["key"]: r for r in admin.get(f"{API}/org/roles").json()["results"]}
    assert admin.patch(f"{API}/org/roles/{roles['reviewer']['id']}", {"permissions": ["project.view"]},
                       format="json").status_code == 403

    # a role manager without 'change.review' cannot mint a role that has it
    admin.post(f"{API}/org/roles", {"key": "role-mgr", "name": "Role Manager",
                                    "permissions": ["role.manage", "member.manage", "project.view"]}, format="json")
    admin.post(f"{API}/org/members", {"email": "mgr@alpha.test", "password": PASSWORD, "role": "role-mgr"},
               format="json")
    mgr = client_for("mgr@alpha.test")
    res = mgr.post(f"{API}/org/roles", {"key": "sneaky", "name": "Sneaky", "permissions": ["change.review"]},
                   format="json")
    assert res.status_code == 403 and res.json()["error"]["code"] == "cannot_grant"


def test_onboarding_a_new_org_needs_no_code_change(world, tmp_path):
    gamma = tmp_path / "gamma.yaml"
    gamma.write_text(
        "slug: gamma\nname: Gamma Homes\ndepartments:\n  - {key: sales, name: Sales}\n"
        "members:\n  - {email: reviewer@gamma.test, full_name: Gamma Reviewer, role: reviewer}\n"
        "projects:\n  - {code: G, name: Gamma Park}\n", encoding="utf-8")
    org, creds = onboard_org(gamma, PASSWORD)
    onboard_org(gamma, PASSWORD)  # idempotent
    assert org.memberships.count() == 1 and set(creds) == {"reviewer@gamma.test"}
    projects = client_for("reviewer@gamma.test").get(f"{API}/projects").json()["results"]
    assert [p["code"] for p in projects] == ["G"]


def test_me_endpoint_lists_permissions(world):
    me = world["marketing"].get(f"{API}/me").json()
    assert me["current"]["role"]["key"] == "marketing"
    assert "change.review" not in me["current"]["permissions"]
    assert "change.view_approved" in me["current"]["permissions"]


def test_session_endpoint_reports_state_without_401(world):
    anon = APIClient().get(f"{API}/auth/session")
    assert anon.status_code == 200 and anon.json() == {"authenticated": False}
    assert world["designer"].get(f"{API}/auth/session").json() == {"authenticated": True}


def test_login_and_logout(world):
    c = APIClient()
    assert c.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": "wrong"}, format="json").status_code == 401
    ok = c.post(f"{API}/auth/login", {"email": "designer@alpha.test", "password": PASSWORD}, format="json")
    assert ok.status_code == 200 and ok.json()["current"]["org"]["slug"] == "alpha"
    assert c.get(f"{API}/projects").status_code == 200
    assert c.post(f"{API}/auth/logout").status_code == 204
    assert c.get(f"{API}/projects").status_code == 401
