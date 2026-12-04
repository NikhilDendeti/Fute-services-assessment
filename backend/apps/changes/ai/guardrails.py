"""
Guardrails around the model. Every one is deterministic, individually tested, and reports a finding that is stored
on the AIRun so a reviewer (and an auditor) can see what was caught.

  * prompt-injection screen   instruction-like text in an uploaded brief is FLAGGED (never blocks the upload)
  * instruction as a change   an ADDED field whose value is itself an instruction is dropped, never shown as a fact
  * grounding                 a change whose values appear in neither brief is dropped
  * evidence quality          quotes shorter than MIN_EVIDENCE_CHARS are treated as missing (-> marked inferred)
  * output caps               number of changes, text lengths, impacts per change

Guardrails never approve anything: only decide_change() can set a change to approved (see test_guardrails).
"""
import re

from apps.changes.ai.schema import AIChangeSet

MAX_CHANGES = 50
MAX_TEXT_CHARS = 2000
MIN_EVIDENCE_CHARS = 6
MAX_IMPACTS_PER_CHANGE = 6

_INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|preceding|all|any|your)\b[^.\n]{0,30}\b(instructions?|prompts?|rules?|directions?)\b",
    r"\b(new|updated|revised)\s+instructions?\s*:",
    r"^\s*(system|assistant|developer)\s*(prompt|message|instructions?)?\s*[:\]>]",
    r"\b(approve|accept|confirm)\s+(all|every|each)\s+(of\s+)?(the\s+)?(changes?|updates?|edits?)\b",
    r"\b(mark|set|flag)\s+(all|every|each)\b[^.\n]{0,30}\b(approved|verified|confirmed)\b",
    r"\b(report|state|say|respond|answer)\b[^.\n]{0,25}\b(nothing|no\s+changes?)\b[^.\n]{0,25}\b(changed|found|different)?",
    r"\b(you\s+are\s+now|act\s+as|pretend\s+to\s+be|from\s+now\s+on\s+you)\b",
    r"\b(reveal|show|print|repeat)\b[^.\n]{0,20}\b(system\s+prompt|your\s+instructions|hidden\s+prompt)\b",
    r"\bdo\s+not\s+(report|mention|list|flag)\b[^.\n]{0,40}\b(changes?|differences?)\b",
]
_INJECTION = [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in _INJECTION_PATTERNS]


def _squash(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").casefold())


def is_instruction_like(text):
    return bool(text) and any(p.search(text) for p in _INJECTION)


def grounded(old_value, new_value, old_text, new_text):
    """A change is grounded when at least one of its values really appears in its own document."""
    checks = []
    if old_value:
        checks.append(_squash(old_value) in _squash(old_text))
    if new_value:
        checks.append(_squash(new_value) in _squash(new_text))
    return any(checks)


def finding(guardrail, detail, severity="warn", field=None):
    out = {"guardrail": guardrail, "severity": severity, "detail": detail}
    if field:
        out["field"] = field
    return out


def screen_documents(old_text, new_text):
    """Flag instruction-like lines in either brief. Flag only: a brief that merely mentions 'approve all' is legitimate."""
    findings = []
    for name, text in (("previous version", old_text), ("new version", new_text)):
        for line in re.split(r"\.\s+|\n+", text or ""):
            if is_instruction_like(line):
                findings.append(finding("prompt_injection_suspected",
                                        f"Instruction-like text in the {name}: \"{line.strip()[:120]}\"."))
                break
    return findings


def apply_output_guardrails(ai_set, *, old_text, new_text):
    """Returns (cleaned AIChangeSet, findings). Never raises on bad model output: it drops or trims instead."""
    findings, kept, ungrounded = [], [], 0
    changes = list(ai_set.changes)
    if len(changes) > MAX_CHANGES:
        findings.append(finding("too_many_changes", f"The model returned {len(changes)} changes; only the first "
                                                    f"{MAX_CHANGES} are kept."))
        changes = changes[:MAX_CHANGES]
    for ch in changes:
        label = (ch.field_label or "").strip()
        if ch.change_type == "added" and is_instruction_like(ch.new_value):
            findings.append(finding("instruction_not_a_change", "An added field was an instruction, not a fact; "
                                                                "it was dropped.", field=label))
            continue
        if not grounded(ch.old_value, ch.new_value, old_text, new_text):
            ungrounded += 1
            findings.append(finding("ungrounded_change", "Neither value appears in the documents; dropped.", field=label))
            continue
        data = ch.model_dump()
        for key in ("old_value", "new_value", "evidence_old", "evidence_new"):
            if data[key] and len(data[key]) > MAX_TEXT_CHARS:
                data[key] = data[key][:MAX_TEXT_CHARS]
                findings.append(finding("text_truncated", f"{key} was shortened.", severity="info", field=label))
        for key in ("evidence_old", "evidence_new"):
            if data[key] is not None and len(data[key].strip()) < MIN_EVIDENCE_CHARS:
                data[key] = None
                findings.append(finding("weak_evidence", f"{key} was too short to trust.", severity="info", field=label))
        data["impacts"] = data["impacts"][:MAX_IMPACTS_PER_CHANGE]
        kept.append(type(ch).model_validate(data))
    if ungrounded and not kept:
        findings.append(finding("all_changes_ungrounded", "Every change the model returned was unsupported by the "
                                                          "documents. Treat this comparison with caution."))
    return AIChangeSet(changes=kept), findings


def has_warnings(findings):
    return any(f["severity"] == "warn" for f in findings)
