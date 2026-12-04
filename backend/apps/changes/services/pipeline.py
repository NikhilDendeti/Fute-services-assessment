"""
The pure part of a comparison: AI output in, reviewable drafts out. No database access, so the evaluation harness
and the production request run exactly the same code (see apps/changes/evals).
"""
from dataclasses import dataclass, field

from apps.changes.ai.validators import validate_changes


@dataclass
class PipelineResult:
    drafts: list
    notes: list = field(default_factory=list)  # why each change was dropped / downgraded / added
    findings: list = field(default_factory=list)  # guardrail findings


def run_pipeline(ai_set, *, old_text, new_text, old_facts, new_facts, departments, rules=None):
    drafts, notes = validate_changes(
        ai_set, old_text=old_text, new_text=new_text, old_facts=old_facts, new_facts=new_facts,
        departments=departments,
    )
    return PipelineResult(drafts, notes)
