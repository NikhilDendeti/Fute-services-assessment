"""Routing-rule admin API: permissions, validation, isolation, audit, preview, and onboarding from YAML."""
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.core.onboarding import onboard_org
from apps.rbac.models import Membership, Role
from apps.tenancy.models import Organisation, OrganisationSettings, RoutingRule
from tests.conftest import API, PASSWORD, SEED, client_for

RULES = f"{API}/org/routing-rules"


def _admin(org="alpha"):
    email = f"admin@{org}.test"
    user = User.objects.create_user(email, PASSWORD)
    Membership.objects.create(user=user, org=Organisation.objects.get(slug=org),
                              role=Role.objects.get(org__isnull=True, key="org_admin"))
    return client_for(email)


def _results(res):
    return res.json()["results"]


def test_only_people_who_can_manage_departments_can_touch_rules(world):
    for who in ("designer", "reviewer", "marketing"):
        assert world[who].get(RULES).status_code == 403
        assert world[who].post(RULES, {"department": "design", "keyword": "lobby"}, format="json").status_code == 403
        assert world[who].post(f"{API}/org/routing-preview", {"field": "x"}, format="json").status_code == 403
    assert _admin().get(RULES).status_code == 200


def test_admin_can_create_edit_and_delete_a_rule_and_it_is_audited(world):
    admin = _admin()
    created = admin.post(RULES, {"department": "design", "keyword": "  Lobby ", "action_template": "Redo {field}"},
                         format="json")
    assert created.status_code == 201 and created.json()["keyword"] == "lobby"  # normalised
    rid = created.json()["id"]
    assert admin.patch(f"{RULES}/{rid}", {"is_active": False}, format="json").json()["is_active"] is False
    assert admin.delete(f"{RULES}/{rid}").status_code == 204
    actions = [a["action"] for a in admin.get(f"{API}/audit-logs?page_size=100").json()["results"]
               if a["action"].startswith("routing_rule.")]
    assert sorted(actions) == ["routing_rule.created", "routing_rule.deleted", "routing_rule.updated"]
    meta = AuditLog.objects.get(action="routing_rule.created").metadata
    assert meta == {"keyword": "lobby", "department": "design", "is_active": True}


def test_validation_and_duplicates(world):
    admin = _admin()
    for bad in ("a", "price!", "<b>", "x" * 51, ""):
        res = admin.post(RULES, {"department": "design", "keyword": bad}, format="json")
        assert res.status_code == 400, bad
    assert admin.post(RULES, {"department": "nowhere", "keyword": "lobby"}, format="json").status_code == 400
    assert admin.post(RULES, {"department": "design", "keyword": "lobby", "action_template": "{evil}"},
                      format="json").status_code == 400
    assert admin.post(RULES, {"department": "design", "keyword": "lobby"}, format="json").status_code == 201
    dup = admin.post(RULES, {"department": "design", "keyword": "LOBBY"}, format="json")
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "rule_exists"


def test_rule_limit_is_enforced(world, monkeypatch):
    from apps.tenancy import routing_views

    admin = _admin()
    monkeypatch.setattr(routing_views, "MAX_RULES_PER_ORG", RoutingRule.objects.filter(org__slug="alpha").count())
    res = admin.post(RULES, {"department": "design", "keyword": "lobby"}, format="json")
    assert res.status_code == 409 and res.json()["error"]["code"] == "rule_limit_reached"


def test_other_organisations_rules_are_invisible_and_untouchable(world):
    alpha_admin, beta_admin = _admin("alpha"), _admin("beta")
    beta_rule = _results(beta_admin.get(f"{RULES}?page_size=200"))[0]
    assert alpha_admin.patch(f"{RULES}/{beta_rule['id']}", {"is_active": False}, format="json").status_code == 404
    assert alpha_admin.delete(f"{RULES}/{beta_rule['id']}").status_code == 404
    assert beta_rule["id"] not in {r["id"] for r in _results(alpha_admin.get(f"{RULES}?page_size=200"))}
    # and a rule cannot point at another organisation's department (keys are per org, so it is simply unknown here)
    beta_only = alpha_admin.post(RULES, {"department": "ops", "keyword": "lobby"}, format="json")
    assert beta_only.status_code == 400


def test_preview_shows_which_departments_a_field_name_would_reach(world):
    admin = _admin()
    body = admin.post(f"{API}/org/routing-preview", {"field": "Clubhouse area"}, format="json").json()
    assert body["routing_enabled"] is True
    assert {m["department"] for m in body["matches"]} == {"design", "marketing", "sales"}
    assert admin.post(f"{API}/org/routing-preview", {"field": "Zzz"}, format="json").json()["matches"] == []
    assert admin.post(f"{API}/org/routing-preview", {"field": ""}, format="json").status_code == 400


def test_the_org_switch_is_part_of_the_settings_api(world):
    admin = _admin()
    res = admin.patch(f"{API}/org/settings", {"use_routing_rules": False}, format="json")
    assert res.status_code == 200 and res.json()["use_routing_rules"] is False
    assert OrganisationSettings.objects.get(org__slug="alpha").use_routing_rules is False
    assert admin.post(f"{API}/org/routing-preview", {"field": "area"}, format="json").json()["routing_enabled"] is False


def test_yaml_rules_are_loaded_additively_and_onboarding_is_idempotent(world):
    alpha = Organisation.objects.get(slug="alpha")
    assert RoutingRule.objects.filter(org=alpha, department__key="sales", keyword="tower").exists()
    admin = _admin()
    admin.post(RULES, {"department": "design", "keyword": "lobby"}, format="json")
    before = RoutingRule.objects.filter(org=alpha).count()
    onboard_org(SEED / "orgs" / "alpha.yaml", PASSWORD)  # run twice
    assert RoutingRule.objects.filter(org=alpha).count() == before  # nothing duplicated, the admin's rule survives
    assert RoutingRule.objects.filter(org=alpha, keyword="lobby").exists()
