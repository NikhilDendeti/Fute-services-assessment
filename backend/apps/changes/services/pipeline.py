"""
The pure part of a comparison: AI output in, reviewable drafts out. No database access, so the evaluation harness
and the production request run exactly the same code (see apps/changes/evals).

  AI output -> output guardrails -> validation against the documents -> routing rules -> drafts
"""
from dataclasses import dataclass, field

from apps.changes.ai import guardrails
from apps.changes.ai.validators import validate_changes
from apps.changes.services.routing import apply_rules


@dataclass
class PipelineResult:
    drafts: list
    notes: list = field(default_factory=list)  # why each change was dropped / downgraded / added
    findings: list = field(default_factory=list)  # guardrail findings

    @property
    def has_warnings(self):
        return guardrails.has_warnings(self.findings)


def run_pipeline(ai_set, *, old_text, new_text, old_facts, new_facts, departments, rules=None, guardrails_on=True):
    findings = []
    if guardrails_on:
        findings += guardrails.screen_documents(old_text, new_text)
        ai_set, more = guardrails.apply_output_guardrails(ai_set, old_text=old_text, new_text=new_text)
        findings += more
    drafts, notes = validate_changes(
        ai_set, old_text=old_text, new_text=new_text, old_facts=old_facts, new_facts=new_facts,
        departments=departments,
    )
    apply_rules(drafts, rules, notes)  # after validation, so a rule can never resurrect a dropped change
    return PipelineResult(drafts, notes, findings)
