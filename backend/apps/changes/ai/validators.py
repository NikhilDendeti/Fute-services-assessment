"""
Never trust AI output. Every AI change is checked against the source documents:
  * same old/new value            -> dropped
  * inconsistent change_type      -> dropped
  * contradicted by parsed facts  -> dropped (e.g. AI invents a change to an unchanged field)
  * quote not found in document   -> kept but evidence_verified=False and is_inferred=True
  * cannot be cross-checked       -> kept but is_inferred=True
  * unknown department            -> impact dropped
"""
import re
from dataclasses import dataclass, field

from apps.projects.services.parsing import slugify_key


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().casefold()


@dataclass
class ImpactDraft:
    department: object
    action: str
    is_inferred: bool = False
    source: str = "ai"  # ai | rule | both


@dataclass
class ChangeDraft:
    field_key: str
    field_label: str
    change_type: str
    old_value: str
    new_value: str
    evidence_old: str
    evidence_new: str
    evidence_verified: bool
    is_inferred: bool
    impacts: list = field(default_factory=list)  # [ImpactDraft]


def _resolve_fact_key(ai_change, old_facts, new_facts):
    """Map the AI's field label to a parsed fact key, falling back to matching by values."""
    key = slugify_key(ai_change.field_label)
    if key in old_facts or key in new_facts:
        return key
    for k in set(old_facts) | set(new_facts):
        if k in key or key in k:
            return k
    for k in set(old_facts) & set(new_facts):
        if norm(old_facts[k]) == norm(ai_change.old_value) and norm(new_facts[k]) == norm(ai_change.new_value):
            return k
    return None


def validate_changes(ai_set, *, old_text, new_text, old_facts, new_facts, departments):
    """
    old_facts/new_facts: {key: value}. departments: {key_or_name_casefold: Department}.
    Returns (drafts, notes) where notes explain every drop/downgrade (stored on the AIRun).
    """
    drafts, notes, seen = [], [], set()
    old_n, new_n = norm(old_text), norm(new_text)

    for ai in ai_set.changes:
        label = ai.field_label.strip()
        key = slugify_key(label)
        ov, nv = (ai.old_value or "").strip(), (ai.new_value or "").strip()
        if not key:
            notes.append({"field": label, "action": "dropped", "reason": "empty field name"})
            continue
        if ai.change_type == "modified" and not (ov and nv):
            notes.append({"field": label, "action": "dropped", "reason": "modified change needs old and new value"})
            continue
        if ai.change_type == "added" and not nv or ai.change_type == "removed" and not ov:
            notes.append({"field": label, "action": "dropped", "reason": "value missing for added/removed change"})
            continue
        if ov and nv and norm(ov) == norm(nv):
            notes.append({"field": label, "action": "dropped", "reason": "old and new value are identical"})
            continue

        inferred = ai.is_inferred
        fact_key = _resolve_fact_key(ai, old_facts, new_facts)
        if fact_key:
            key = fact_key
            o_fact, n_fact = old_facts.get(fact_key), new_facts.get(fact_key)
            if o_fact is not None and n_fact is not None and norm(o_fact) == norm(n_fact):
                notes.append({"field": label, "action": "dropped",
                              "reason": "contradicted by the documents: value is unchanged"})
                continue
        elif old_facts and new_facts:
            inferred = True
            notes.append({"field": label, "action": "marked_inferred", "reason": "could not be cross-checked"})

        if key in seen:
            notes.append({"field": label, "action": "dropped", "reason": "duplicate field"})
            continue
        seen.add(key)

        ev_old, ev_new = (ai.evidence_old or "").strip(), (ai.evidence_new or "").strip()
        old_ok = (not ov) or (bool(ev_old) and norm(ev_old) in old_n)
        new_ok = (not nv) or (bool(ev_new) and norm(ev_new) in new_n)
        verified = old_ok and new_ok
        if not verified:
            inferred = True
            notes.append({"field": label, "action": "marked_inferred", "reason": "evidence quote not found in document"})

        draft = ChangeDraft(key, label, ai.change_type, ov, nv, ev_old, ev_new, verified, inferred)
        used = set()
        for imp in ai.impacts:
            dept = departments.get(norm(imp.department)) or departments.get(slugify_key(imp.department))
            if dept is None:
                notes.append({"field": label, "action": "impact_dropped", "reason": f"unknown department '{imp.department}'"})
                continue
            if dept.pk in used:
                continue
            used.add(dept.pk)
            draft.impacts.append(ImpactDraft(dept, imp.suggested_action.strip()[:500], imp.is_inferred or inferred))
        drafts.append(draft)
    return drafts, notes
