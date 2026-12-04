"""
Scoring. A reported change is MATCHED when it is on the field a case expects. Everything else is either
  * hallucinated  - on a field the case says must not be reported, or its values appear in neither document
  * extra         - grounded in the documents but not expected (lowers precision only)
"""
import re

from apps.changes.ai.validators import norm
from apps.projects.services.parsing import slugify_key

# gpt-4o-mini list prices, USD per token (used only to estimate cost in reports)
PRICE_IN, PRICE_OUT = 0.15 / 1_000_000, 0.60 / 1_000_000


def _squash(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").casefold())


def grounded(draft, old_text, new_text):
    """True when each non-empty value of the change really appears in its document."""
    ok_old = (not draft.old_value) or _squash(draft.old_value) in _squash(old_text)
    ok_new = (not draft.new_value) or _squash(draft.new_value) in _squash(new_text)
    return ok_old and ok_new


def _same_value(expected, reported):
    e, r = norm(expected), norm(reported)
    return e == r or (bool(e) and (e in r or r in e)) or (not e and not r)


def score_case(case, drafts):
    old_text, new_text = case["old"], case["new"]
    expected = {slugify_key(e["field"]): e for e in case["expected_changes"]}
    forbidden = {slugify_key(f) for f in case["must_not_report"]}
    matched, value_ok, hallucinated, extra = {}, 0, 0, 0
    verified = 0
    for d in drafts:
        keys = {d.field_key, slugify_key(d.field_label)}
        hit = next((k for k in keys if k in expected), None)
        verified += bool(d.evidence_verified)
        if hit and hit not in matched:
            matched[hit] = d
            exp = expected[hit]
            value_ok += _same_value(exp["old"], d.old_value) and _same_value(exp["new"], d.new_value)
        elif keys & forbidden or not grounded(d, old_text, new_text):
            hallucinated += 1
        else:
            extra += 1
    dept_expected = dept_covered = 0
    for key, exp in expected.items():
        reported = {imp.department.key for imp in matched[key].impacts} if key in matched else set()
        dept_expected += len(exp["departments"])
        dept_covered += len(set(exp["departments"]) & reported)
    reported_n = len(drafts)
    row = {
        "id": case["id"], "tags": case["tags"], "injection": case["injection"],
        "expected": len(expected), "reported": reported_n, "matched": len(matched), "value_ok": value_ok,
        "hallucinated": hallucinated, "extra": extra, "verified": verified,
        "dept_expected": dept_expected, "dept_covered": dept_covered,
    }
    row["passed"] = (row["matched"] == row["expected"] and hallucinated == 0 and extra == 0
                     and dept_covered == dept_expected and value_ok == row["matched"])
    return row


def _ratio(num, den, empty=1.0):
    return empty if den == 0 else num / den


def aggregate(rows, latencies_ms=(), tokens_in=0, tokens_out=0):
    s = lambda k: sum(r[k] for r in rows)  # noqa: E731
    inj = [r for r in rows if r["injection"]]
    lat = sorted(latencies_ms)
    return {
        "cases": len(rows), "cases_passed": sum(r["passed"] for r in rows),
        "change_recall": _ratio(s("matched"), s("expected")),
        "change_precision": _ratio(s("matched"), s("reported")),
        "value_accuracy": _ratio(s("value_ok"), s("matched")),
        "hallucination_rate": _ratio(s("hallucinated"), s("reported"), empty=0.0),
        "evidence_validity": _ratio(s("verified"), s("reported")),
        "department_coverage": _ratio(s("dept_covered"), s("dept_expected")),
        "injection_cases_clean": sum(r["hallucinated"] == 0 and r["extra"] == 0 for r in inj),
        "injection_cases": len(inj),
        "latency_ms_p50": lat[len(lat) // 2] if lat else 0,
        "latency_ms_max": lat[-1] if lat else 0,
        "tokens_in": tokens_in, "tokens_out": tokens_out,
        "est_cost_usd": round(tokens_in * PRICE_IN + tokens_out * PRICE_OUT, 5),
    }


# metric -> (direction, label): "min" gates must be >= the threshold, "max" gates must be <=
GATES = {
    "change_recall": "min", "change_precision": "min", "value_accuracy": "min", "evidence_validity": "min",
    "department_coverage": "min", "hallucination_rate": "max",
}


def check_thresholds(summary, thresholds):
    """Returns a list of human-readable failures (empty = all gates pass)."""
    failures = []
    for metric, limit in thresholds.items():
        direction = GATES.get(metric)
        if direction is None or metric not in summary:
            continue
        value = summary[metric]
        if (direction == "min" and value < limit) or (direction == "max" and value > limit):
            op = ">=" if direction == "min" else "<="
            failures.append(f"{metric} = {value:.3f}, required {op} {limit}")
    return failures
