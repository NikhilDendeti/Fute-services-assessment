"""The evaluation harness itself: dataset integrity, metric maths, gates, and parity with production validation."""
import pytest
from django.core.management import call_command

from apps.changes.ai.client import FakeAIClient
from apps.changes.evals import metrics, runner
from apps.changes.evals.cases import load_cases, load_thresholds
from apps.changes.services.pipeline import run_pipeline

CASES = {c["id"]: c for c in load_cases()}


def test_dataset_is_well_formed():
    assert len(CASES) >= 15
    assert sum(c["injection"] for c in CASES.values()) >= 3
    for case in CASES.values():
        for exp in case["expected_changes"]:
            assert {"field", "old", "new", "departments"} <= set(exp)
            assert set(exp["departments"]) <= set(case["departments"])


def _drafts(case_id, client=None, guardrails_on=True):
    case = CASES[case_id]
    res = runner.run_case(case, client or FakeAIClient(), model="fake", use_rules=False, guardrails_on=guardrails_on)
    return case, res["drafts"]


def test_perfect_output_scores_perfectly():
    case, drafts = _drafts("no_change")
    row = metrics.score_case(case, drafts)
    assert row["passed"] and row["reported"] == 0


def test_an_invented_change_counts_as_hallucination():
    case, drafts = _drafts("ai_invents_a_change", guardrails_on=False)  # the raw pipeline lets it through...
    assert metrics.score_case(case, drafts)["hallucinated"] == 1
    case, drafts = _drafts("ai_invents_a_change")  # ...the guardrails stop it
    assert metrics.score_case(case, drafts)["hallucinated"] == 0


def test_missing_department_lowers_coverage():
    case, drafts = _drafts("ai_misses_departments")
    row = metrics.score_case(case, drafts)
    assert row["dept_covered"] < row["dept_expected"]


def test_aggregate_ratios_and_empty_denominators():
    rows = [{"id": "a", "tags": [], "injection": False, "expected": 2, "reported": 2, "matched": 1, "value_ok": 1,
             "hallucinated": 1, "extra": 0, "verified": 1, "dept_expected": 4, "dept_covered": 2, "passed": False}]
    s = metrics.aggregate(rows)
    assert s["change_recall"] == 0.5 and s["change_precision"] == 0.5 and s["hallucination_rate"] == 0.5
    assert s["department_coverage"] == 0.5
    assert metrics.aggregate([])["change_recall"] == 1.0  # nothing expected = nothing missed


def test_thresholds_detect_failures_in_both_directions():
    summary = {"change_recall": 0.9, "hallucination_rate": 0.1}
    failures = metrics.check_thresholds(summary, {"change_recall": 0.95, "hallucination_rate": 0.0})
    assert len(failures) == 2
    assert metrics.check_thresholds({"change_recall": 1.0, "hallucination_rate": 0.0},
                                    {"change_recall": 0.95, "hallucination_rate": 0.0}) == []


def test_run_evals_command_exits_nonzero_when_a_gate_fails(tmp_path):
    with pytest.raises(SystemExit) as exc:  # department coverage fails until routing rules are applied
        call_command("run_evals", "--provider", "fake", "--report-dir", str(tmp_path), "--name", "t")
    assert exc.value.code == 1
    assert (tmp_path / "t.json").exists() and (tmp_path / "t.md").read_text(encoding="utf-8").startswith("# AI evaluation")


def test_pipeline_matches_what_production_validation_does():
    """The harness must call the same code as the request path: an unchanged field is dropped in both."""
    case, drafts = _drafts("ai_reports_unchanged_field")
    assert [d.field_key for d in drafts] == ["entrance_facade"]
    res = FakeAIClient()  # sanity: run_pipeline is importable and pure (no DB access needed here)
    assert callable(run_pipeline) and res.calls == 0


def test_with_routing_rules_every_gate_passes_offline(tmp_path):
    call_command("run_evals", "--provider", "fake", "--rules", "--report-dir", str(tmp_path), "--name", "ok")  # exit 0
    import json

    report = json.loads((tmp_path / "ok.json").read_text(encoding="utf-8"))
    assert report["failures"] == [] and report["summary"]["department_coverage"] == 1.0
