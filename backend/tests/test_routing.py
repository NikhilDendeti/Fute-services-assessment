"""Department routing rules: matching, merging, per-org isolation, defaults, and the effect on notifications."""
from types import SimpleNamespace

from apps.alerts.models import Alert
from apps.changes.ai.validators import ChangeDraft, ImpactDraft
from apps.changes.models import Change, ChangeImpact
from apps.changes.services import routing
from apps.changes.services.routing import RuleSpec, apply_rules, matching_rules
from apps.tenancy.models import Department, Organisation, OrganisationSettings, RoutingRule
from apps.tenancy.services import ensure_default_rules
from tests.conftest import API

DESIGN = SimpleNamespace(pk="design", key="design", name="Design")
SALES = SimpleNamespace(pk="sales", key="sales", name="Sales")


def _draft(label, *impacts):
    return ChangeDraft("k", label, "modified", "a", "b", "", "", True, False, list(impacts))


# --- matching ----------------------------------------------------------------------------------------------

def test_keywords_match_whole_words_and_word_starts_only():
    rules = [RuleSpec(SALES, "area", ""), RuleSpec(SALES, "sale", ""), RuleSpec(DESIGN, "floor plan", "")]
    assert matching_rules("Clubhouse area", rules) == [rules[0]]
    assert matching_rules("Wholesale terms", rules) == []  # 'sale' is in the middle of a word
    assert matching_rules("Calendar", rules) == []  # 'area' is not at the start of a word
    assert matching_rules("Sales gallery", rules) == [rules[1]]
    assert matching_rules("Typical FLOOR   Plan", rules) == [rules[2]]  # case and spacing do not matter


def test_rules_look_at_the_field_name_not_the_values():
    draft = _draft("Entrance facade")
    draft.new_value = "the price is up"
    apply_rules([draft], [RuleSpec(SALES, "price", "")], [])
    assert draft.impacts == []


# --- merging -----------------------------------------------------------------------------------------------

def test_rule_adds_missing_departments_and_confirms_ones_the_ai_found():
    draft = _draft("Clubhouse area", ImpactDraft(DESIGN, "AI action"))
    notes = []
    apply_rules([draft], [RuleSpec(DESIGN, "clubhouse", ""), RuleSpec(SALES, "area", "")], notes)
    by = {i.department.key: i for i in draft.impacts}
    assert by["design"].source == "both" and by["design"].action == "AI action"  # the AI's wording is kept
    assert by["sales"].source == "rule" and not by["sales"].is_inferred
    assert len(draft.impacts) == 2  # never a duplicate department
    assert [n["action"] for n in notes] == ["routing_rule_added"]


def test_custom_template_is_used_and_a_broken_one_cannot_break_a_comparison():
    draft = _draft("Clubhouse area")
    apply_rules([draft], [RuleSpec(SALES, "area", "Update the {field} sheet for {department}")], [])
    assert draft.impacts[0].action == "Update the Clubhouse area sheet for Sales"
    broken = _draft("Clubhouse area")
    apply_rules([broken], [RuleSpec(SALES, "area", "Fix {nonsense}")], [])
    assert broken.impacts[0].action.startswith("Review 'Clubhouse area'")


def test_no_rules_changes_nothing():
    draft = _draft("Clubhouse area", ImpactDraft(DESIGN, "x"))
    apply_rules([draft], [], [])
    assert [i.source for i in draft.impacts] == ["ai"]


def test_keyword_validation_pattern():
    assert routing.KEYWORD_RE.match("floor plan") and routing.KEYWORD_RE.match("bhk")
    for bad in ("a", "x" * 51, "price!", "<script>", "Price"):
        assert not routing.KEYWORD_RE.match(bad)


# --- through the real comparison flow -----------------------------------------------------------------------

def _impacts(comparison_id):
    out = {}
    for c in Change.objects.filter(comparison_id=comparison_id):
        out[c.field_label] = {i.department.key: i.source for i in c.impacts.select_related("department")}
    return out


def test_sample_brief_routes_to_every_department_that_must_act(compared):
    _, comparison = compared
    impacts = _impacts(comparison["id"])
    assert set(impacts["Entrance facade"]) == {"design", "marketing"}
    assert set(impacts["Clubhouse area"]) == {"design", "sales", "marketing"}
    assert set(impacts["Sales gallery opening"]) == {"sales", "marketing"}
    assert impacts["Clubhouse area"]["design"] == "rule"  # the offline AI only suggested sales + marketing
    assert impacts["Clubhouse area"]["sales"] == "both"


def test_switching_rules_off_leaves_only_the_ai_suggestions(world):
    from tests.test_guardrails import _compare

    OrganisationSettings.objects.filter(org__slug="alpha").update(use_routing_rules=False)
    comparison = _compare(world).json()
    impacts = _impacts(comparison["id"])
    assert set(impacts["Clubhouse area"]) == {"sales", "marketing"}
    assert all(src == "ai" for per in impacts.values() for src in per.values())


def test_another_orgs_rules_never_apply(world):
    from tests.test_guardrails import _compare

    beta = Organisation.objects.get(slug="beta")
    RoutingRule.objects.create(org=beta, department=Department.objects.get(org=beta, key="design"), keyword="opening")
    comparison = _compare(world).json()
    assert "design" not in _impacts(comparison["id"])["Sales gallery opening"]  # Alpha's own rules decide
    alpha = Organisation.objects.get(slug="alpha")
    assert all(r.department.org_id == alpha.id for r in routing.load_rules(alpha))


def test_a_rule_added_department_is_alerted_when_the_change_is_approved(compared):
    world, comparison = compared
    clubhouse = Change.objects.get(comparison_id=comparison["id"], field_label="Clubhouse area")
    res = world["reviewer"].post(f"{API}/changes/{clubhouse.id}/approve", {"comment": "ok"}, format="json")
    assert res.status_code == 200
    designer_alerts = Alert.objects.filter(change=clubhouse, kind="impact", recipient__user__email="designer@alpha.test")
    assert designer_alerts.count() == 1  # design was only reached through the routing rule
    assert ChangeImpact.objects.get(change=clubhouse, department__key="design").source == "rule"


# --- defaults ----------------------------------------------------------------------------------------------

def test_default_rules_are_created_once_and_never_come_back(world):
    alpha = Organisation.objects.get(slug="alpha")
    assert RoutingRule.objects.filter(org=alpha).exists()  # onboarding seeded them
    assert ensure_default_rules(alpha) == 0  # idempotent
    RoutingRule.objects.filter(org=alpha).delete()
    assert ensure_default_rules(alpha) == 0  # an admin who cleared them is not overridden
    assert not RoutingRule.objects.filter(org=alpha).exists()


def test_default_rules_only_cover_departments_that_exist(world):
    alpha = Organisation.objects.get(slug="alpha")
    assert set(RoutingRule.objects.filter(org=alpha).values_list("department__key", flat=True)) == {
        "design", "marketing", "sales"}
