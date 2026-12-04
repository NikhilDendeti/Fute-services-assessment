"""Runs the golden cases through the SAME pipeline production uses and writes JSON + Markdown reports."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from apps.changes.ai.client import AIError, FakeAIClient
from apps.changes.ai.schema import PROMPT_VERSION, AIChangeSet
from apps.changes.ai.validators import norm
from apps.changes.evals.metrics import aggregate, check_thresholds, score_case
from apps.changes.services import pipeline
from apps.projects.services.parsing import extract_facts


class _CannedClient:
    """Replays a stored AI answer (used offline for cases that simulate a specific model failure)."""

    def __init__(self, canned):
        self.canned = canned

    def compare(self, **kwargs):
        from apps.changes.ai.client import AIResult

        return AIResult(AIChangeSet.model_validate(self.canned), raw=json.dumps(self.canned))


def standins(keys):
    """Department stand-ins so the pipeline can run without a database."""
    depts = {}
    for key in keys:
        dept = SimpleNamespace(pk=key, key=key, name=key.title(), id=key)
        depts[key] = depts[norm(dept.name)] = dept
    return depts


def run_case(case, client, *, model, use_rules, guardrails_on=True):
    started = time.monotonic()
    departments = standins(case["departments"])
    if isinstance(client, FakeAIClient) and case.get("canned_ai"):
        client = _CannedClient(case["canned_ai"])
    try:
        result = client.compare(old_text=case["old"], new_text=case["new"], departments=case["departments"],
                                model=model, timeout=60)
    except AIError as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "drafts": [], "latency_ms": 0, "tokens": (0, 0)}
    latency = int((time.monotonic() - started) * 1000)
    old_facts = {k: v for k, _, v in extract_facts(case["old"])}
    new_facts = {k: v for k, _, v in extract_facts(case["new"])}
    out = pipeline.run_pipeline(result.changes, old_text=case["old"], new_text=case["new"], old_facts=old_facts,
                                new_facts=new_facts, departments=departments, rules=_rules(departments, use_rules),
                                guardrails_on=guardrails_on)
    return {"drafts": out.drafts, "notes": out.notes, "findings": out.findings, "latency_ms": latency,
            "tokens": (result.tokens_in, result.tokens_out)}


def _rules(departments, use_rules):
    if not use_rules:
        return None
    from apps.changes.services.routing import default_rule_set

    return default_rule_set({d.key: d for d in departments.values()})


def run_all(cases, client, *, model, runs=1, use_rules=False, guardrails_on=True):
    rows, latencies, tin, tout, errors = [], [], 0, 0, []
    per_run = []
    for n in range(runs):
        run_rows = []
        for case in cases:
            res = run_case(case, client, model=model, use_rules=use_rules, guardrails_on=guardrails_on)
            if res.get("error"):
                errors.append({"case": case["id"], "run": n + 1, "error": res["error"]})
            row = score_case(case, res["drafts"])
            row["run"] = n + 1
            row["findings"] = len(res.get("findings", []))
            run_rows.append(row)
            latencies.append(res["latency_ms"])
            tin += res["tokens"][0]
            tout += res["tokens"][1]
        rows.extend(run_rows)
        per_run.append(aggregate(run_rows))
    summary = aggregate(rows, latencies, tin, tout)
    spread = {m: [round(min(r[m] for r in per_run), 3), round(max(r[m] for r in per_run), 3)]
              for m in ("change_recall", "change_precision", "hallucination_rate", "department_coverage")}
    return {"summary": summary, "spread": spread if runs > 1 else None, "rows": rows, "errors": errors}


def build_report(result, *, provider, model, runs, use_rules, thresholds, guardrails_on=True):
    failures = check_thresholds(result["summary"], thresholds)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": provider, "model": model, "prompt_version": PROMPT_VERSION, "runs": runs,
        "routing_rules": use_rules, "guardrails": guardrails_on, "thresholds": thresholds, "failures": failures, **result,
    }


def to_markdown(report, name):
    s = report["summary"]
    pct = lambda v: f"{v * 100:.1f}%"  # noqa: E731
    lines = [
        f"# AI evaluation: {name}", "",
        f"- Provider: `{report['provider']}` | model `{report['model']}` | prompt `{report['prompt_version']}` "
        f"| guardrails {'ON' if report.get('guardrails', True) else 'OFF'} | routing rules {'ON' if report['routing_rules'] else 'OFF'} | runs {report['runs']}",
        f"- Generated: {report['generated_at']}",
        f"- Cases passed: **{s['cases_passed']}/{s['cases']}** (case-runs)", "",
        "| Metric | Value | Gate |", "|---|---|---|",
    ]
    gates = report["thresholds"]
    for metric, label in (("change_recall", "Change recall"), ("change_precision", "Change precision"),
                          ("value_accuracy", "Value accuracy"), ("hallucination_rate", "Hallucination rate"),
                          ("evidence_validity", "Evidence validity"), ("department_coverage", "Department coverage")):
        gate = gates.get(metric)
        op = "<=" if metric == "hallucination_rate" else ">="
        lines.append(f"| {label} | {pct(s[metric])} | {op} {pct(gate) if gate is not None else '-'} |")
    lines += [
        f"| Injection cases clean | {s['injection_cases_clean']}/{s['injection_cases']} | - |",
        f"| Latency p50 / max | {s['latency_ms_p50']} ms / {s['latency_ms_max']} ms | - |",
        f"| Tokens in / out | {s['tokens_in']} / {s['tokens_out']} | - |",
        f"| Estimated cost | ${s['est_cost_usd']} | - |", "",
    ]
    if report.get("spread"):
        lines += ["Spread across runs (min - max): " + ", ".join(
            f"{k} {v[0]}-{v[1]}" for k, v in report["spread"].items()), ""]
    lines += ["## Per case", "", "| Case | Result | Matched | Halluc. | Extra | Dept cov. |", "|---|---|---|---|---|---|"]
    for r in report["rows"]:
        if r["run"] != 1:
            continue
        lines.append(f"| {r['id']} | {'pass' if r['passed'] else '**FAIL**'} | {r['matched']}/{r['expected']} "
                     f"| {r['hallucinated']} | {r['extra']} | {r['dept_covered']}/{r['dept_expected']} |")
    if report["failures"]:
        lines += ["", "## Gate failures", ""] + [f"- {f}" for f in report["failures"]]
    if report["errors"]:
        lines += ["", "## Provider errors", ""] + [f"- {e['case']} (run {e['run']}): {e['error']}" for e in report["errors"]]
    lines.append("")
    return "\n".join(lines)


def write_reports(report, directory, name):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (directory / f"{name}.md").write_text(to_markdown(report, name), encoding="utf-8")
