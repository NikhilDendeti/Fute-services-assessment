"""AI provider abstraction. The OpenAI key is read server-side from env; nothing here reaches the browser."""
import json
from dataclasses import dataclass

from django.conf import settings
from pydantic import ValidationError

from apps.changes.ai.schema import (SYSTEM_PROMPT, AIChange, AIChangeSet, AIImpact, build_user_prompt,
                                    json_schema)
from apps.projects.services.parsing import extract_facts, slugify_key


class AIError(Exception):
    run_status = "provider_error"
    code = "ai_provider_error"


class AITimeout(AIError):
    run_status = "timeout"
    code = "ai_timeout"


class AIProviderError(AIError):
    run_status = "provider_error"
    code = "ai_provider_error"


class AIInvalidOutput(AIError):
    run_status = "invalid_output"
    code = "ai_invalid_output"


@dataclass
class AIResult:
    changes: AIChangeSet
    tokens_in: int = 0
    tokens_out: int = 0
    raw: str = ""


class OpenAIClient:
    def compare(self, *, old_text, new_text, departments, model, timeout):
        import openai

        if not settings.OPENAI_API_KEY:
            raise AIProviderError("OPENAI_API_KEY is not configured.")
        client = openai.OpenAI(api_key=settings.OPENAI_API_KEY, timeout=timeout, max_retries=1)
        kwargs = {}
        if settings.OPENAI_TEMPERATURE is not None:
            kwargs["temperature"] = settings.OPENAI_TEMPERATURE
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(old_text, new_text, departments)},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "change_set", "strict": True, "schema": json_schema()},
                },
                **kwargs,
            )
        except openai.APITimeoutError as exc:
            raise AITimeout(str(exc)) from exc
        except openai.APIError as exc:  # connection errors, rate limits, auth, 5xx ...
            raise AIProviderError(f"{type(exc).__name__}: {exc}") from exc

        choice = resp.choices[0]
        raw = choice.message.content or ""
        usage = getattr(resp, "usage", None)
        tokens_in = getattr(usage, "prompt_tokens", 0) or 0
        tokens_out = getattr(usage, "completion_tokens", 0) or 0
        if getattr(choice.message, "refusal", None):
            raise AIInvalidOutput("The model refused the request.")
        if choice.finish_reason == "length":
            raise AIInvalidOutput("The model output was truncated.")
        try:
            parsed = AIChangeSet.model_validate(json.loads(raw))
        except (json.JSONDecodeError, ValidationError) as exc:
            err = AIInvalidOutput(f"Output did not match the schema: {exc}")
            err.raw, err.tokens_in, err.tokens_out = raw, tokens_in, tokens_out
            raise err from exc
        return AIResult(parsed, tokens_in, tokens_out, raw)


# keyword -> departments, used only by the offline FakeAIClient
_FAKE_DEPT_RULES = [
    (("facade", "colour", "color", "material", "finish"), ["design", "marketing"]),
    (("area", "sqm", "size", "mix", "unit"), ["sales", "marketing"]),
    (("opening", "date", "launch", "gallery"), ["sales", "marketing"]),
]


class FakeAIClient:
    """Deterministic offline client (rule-based diff). Used in tests and when no API key is available.
    `error` lets tests simulate failures: 'timeout' | 'provider' | 'invalid'. `extra` injects extra
    (possibly hallucinated) AIChange objects so validators can be exercised."""

    def __init__(self, error=None, extra=None):
        self.error = error
        self.extra = extra or []
        self.calls = 0

    def compare(self, *, old_text, new_text, departments, model, timeout):
        self.calls += 1
        if self.error == "timeout":
            raise AITimeout("simulated timeout")
        if self.error == "provider":
            raise AIProviderError("simulated provider outage")
        if self.error == "invalid":
            raise AIInvalidOutput("simulated invalid output")

        old = {k: (label, value) for k, label, value in extract_facts(old_text)}
        new = {k: (label, value) for k, label, value in extract_facts(new_text)}
        changes = []
        for key in list(old) + [k for k in new if k not in old]:
            o, n = old.get(key), new.get(key)
            if o and n and o[1].casefold() == n[1].casefold():
                continue
            label = (n or o)[0]
            ctype = "modified" if o and n else ("added" if n else "removed")
            depts = next((d for words, d in _FAKE_DEPT_RULES if any(w in key for w in words)), ["marketing"])
            changes.append(AIChange(
                field_label=label, change_type=ctype,
                old_value=o[1] if o else None, new_value=n[1] if n else None,
                evidence_old=f"{o[0]}: {o[1]}" if o else None,
                evidence_new=f"{n[0]}: {n[1]}" if n else None,
                impacts=[AIImpact(department=d, suggested_action=f"Review '{label}' materials and update them.")
                         for d in depts if d in departments],
            ))
        changes.extend(self.extra)
        return AIResult(AIChangeSet(changes=changes), tokens_in=0, tokens_out=0, raw=json.dumps(
            {"changes": [c.model_dump() for c in changes]}))


def get_ai_client():
    if settings.AI_PROVIDER == "fake":
        return FakeAIClient()
    return OpenAIClient()
