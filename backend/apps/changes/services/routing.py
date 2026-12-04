"""
Department routing rules. The AI suggests which departments a change affects, but a model can miss one; a rule
makes the important cases certain. Rules match the FIELD LABEL only (never the values), by word or word start,
so 'area' matches "Clubhouse area" but 'sale' does not match "wholesale".
"""
import re
from collections import namedtuple

from apps.changes.ai.validators import ImpactDraft

RuleSpec = namedtuple("RuleSpec", "department keyword action_template")

MAX_RULES_PER_ORG = 200
KEYWORD_RE = re.compile(r"^[a-z0-9][a-z0-9 \-]{1,49}$")

# Conservative starting point, created once per organisation and editable afterwards (Admin -> Routing).
DEFAULT_KEYWORDS = {
    "design": ["facade", "elevation", "material", "finish", "colour", "color", "layout", "floor plan", "drawing",
               "specification", "clubhouse", "landscape", "garden", "pool"],
    "marketing": ["facade", "colour", "color", "render", "brochure", "launch", "opening", "gallery", "event",
                  "clubhouse", "amenity", "amenities", "branding", "tagline", "campaign", "swimming", "pool"],
    "sales": ["price", "pricing", "area", "sqm", "size", "mix", "unit", "bhk", "availability", "possession",
              "handover", "payment", "opening", "gallery", "clubhouse", "amenity", "amenities", "parking", "carpet"],
}


def normalise_keyword(value):
    return re.sub(r"\s+", " ", (value or "").strip().casefold())


def default_rule_set(departments_by_key):
    """Specs for the departments that exist (used by the evals, which have no database)."""
    return [RuleSpec(departments_by_key[key], kw, "")
            for key, words in DEFAULT_KEYWORDS.items() if key in departments_by_key for kw in words]


def load_rules(org):
    from apps.tenancy.models import RoutingRule

    qs = RoutingRule.objects.for_org(org).filter(is_active=True).select_related("department")
    return [RuleSpec(r.department, r.keyword, r.action_template) for r in qs]


def _pattern(keyword):
    return re.compile(r"(?<![a-z0-9])" + re.escape(keyword).replace(r"\ ", r"\s+"))


def matching_rules(label, rules):
    """[(rule, ...)] for rules whose keyword starts a word in the field label."""
    text = (label or "").casefold()
    return [r for r in rules if _pattern(r.keyword).search(text)]


def _action(rule, label):
    template = rule.action_template or "Review '{field}': it affects {department}."
    try:
        return template.format(field=label, department=rule.department.name)[:500]
    except (KeyError, IndexError, ValueError):  # a malformed admin-written template must never break a comparison
        return f"Review '{label}': it affects {rule.department.name}."


def apply_rules(drafts, rules, notes):
    """Adds every missing department a rule requires, and marks impacts the AI and a rule agree on."""
    if not rules:
        return drafts
    for draft in drafts:
        by_dept = {imp.department.pk: imp for imp in draft.impacts}
        for rule in matching_rules(draft.field_label, rules):
            existing = by_dept.get(rule.department.pk)
            if existing is not None:
                if existing.source == "ai":
                    existing.source = "both"
                continue
            imp = ImpactDraft(rule.department, _action(rule, draft.field_label), False, "rule")
            draft.impacts.append(imp)
            by_dept[rule.department.pk] = imp
            notes.append({"field": draft.field_label, "action": "routing_rule_added",
                          "reason": f"{rule.department.name} added: field name matches the rule '{rule.keyword}'"})
    return drafts
