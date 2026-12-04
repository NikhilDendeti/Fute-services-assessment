"""
Comparison flow (runs synchronously inside the request for the MVP; `execute()` can be moved
into a Celery/RQ task unchanged and the client can poll GET /comparisons/{id}).
Changes are written ONLY on success, in one transaction -> a failed run never leaves partial data
and a retry never creates duplicates.
"""
import hashlib
import logging
import time
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.api.errors import ServiceError
from apps.audit.models import record
from apps.changes.ai import client as ai_client_module
from apps.changes.ai.client import AIError
from apps.changes.ai.schema import PROMPT_VERSION
from apps.changes.ai.validators import norm
from apps.changes.models import AIRun, Change, ChangeImpact, Comparison
from apps.changes.services.pipeline import run_pipeline
from apps.changes.services.routing import load_rules
from apps.changes.signals import comparison_completed
from apps.projects.models import DocumentVersion, VersionFact
from apps.tenancy.models import Department
from apps.tenancy.services import ensure_default_rules, get_org_settings

log = logging.getLogger(__name__)


def org_day_start(org_settings):
    """Start of 'today' in the ORGANISATION's timezone (not UTC): the daily AI limit resets at local midnight."""
    try:
        tz = ZoneInfo(org_settings.timezone or "UTC")
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    return timezone.now().astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)


def _check_quota(org, org_settings):
    used = AIRun.objects.for_org(org).filter(started_at__gte=org_day_start(org_settings)).count()
    if used >= org_settings.daily_ai_limit:
        raise ServiceError("ai_quota_exceeded", "Daily AI comparison limit reached for this organisation.", 429)


def start_comparison(*, membership, project, from_version, to_version, request=None):
    if settings.AI_KILL_SWITCH:  # operator emergency stop: no new AI calls, existing results stay readable
        raise ServiceError("ai_disabled", "AI comparisons are temporarily disabled by an administrator.", 503)
    org = project.org
    if from_version.project_id != project.id or to_version.project_id != project.id:
        raise ServiceError("invalid_version_pair", "Both versions must belong to this project.", 422)
    if from_version.version_number >= to_version.version_number:
        raise ServiceError("invalid_version_pair", "from_version must be older than to_version.", 422)
    if len(from_version.content_text) + len(to_version.content_text) > settings.AI_MAX_INPUT_CHARS:
        raise ServiceError("documents_too_large", "Documents are too large to compare.", 422)

    org_settings = get_org_settings(org)
    model = org_settings.ai_model or settings.OPENAI_MODEL
    input_hash = hashlib.sha256(
        f"{from_version.content_sha256}:{to_version.content_sha256}:{PROMPT_VERSION}:{model}".encode()
    ).hexdigest()

    with transaction.atomic():
        comparison, created = Comparison.objects.select_for_update().get_or_create(
            from_version=from_version, to_version=to_version,
            defaults={"org": org, "project": project, "requested_by": membership.user},
        )
        if not created:
            if comparison.status == Comparison.Status.SUCCEEDED and comparison.input_hash == input_hash:
                return comparison, False  # cached: same inputs, no new AI call
            stale = timezone.now() - comparison.updated_at > timedelta(seconds=settings.AI_TIMEOUT_SECONDS * 3)
            if comparison.status == Comparison.Status.RUNNING and not stale:
                raise ServiceError("comparison_in_progress", "This comparison is already running.", 409)
            if comparison.attempt_count >= settings.AI_MAX_ATTEMPTS:
                raise ServiceError("max_attempts_reached", "Maximum AI attempts reached for this comparison.", 409)
        _check_quota(org, org_settings)
        comparison.status = Comparison.Status.RUNNING
        comparison.attempt_count += 1
        comparison.error_code = comparison.error_message = ""
        comparison.input_hash = input_hash
        comparison.prompt_version = PROMPT_VERSION
        comparison.requested_by = membership.user
        comparison.completed_at = None
        comparison.save()
        run = AIRun.objects.create(org=org, comparison=comparison, attempt_no=comparison.attempt_count, model=model)

    record(org=org, actor=membership.user, action="comparison.started", entity=comparison,
           metadata={"attempt": run.attempt_no}, request=request)
    execute(comparison, run, model, org_settings)
    comparison.refresh_from_db()
    return comparison, True


def execute(comparison, run, model, org_settings):
    org = comparison.org
    departments = {}
    for dept in Department.objects.for_org(org):
        departments[norm(dept.name)] = dept
        departments[dept.key] = dept

    old_v, new_v = comparison.from_version, comparison.to_version
    started = time.monotonic()
    try:
        result = ai_client_module.get_ai_client().compare(
            old_text=old_v.content_text, new_text=new_v.content_text,
            departments=sorted({d.key for d in departments.values()}),
            model=model, timeout=settings.AI_TIMEOUT_SECONDS,
        )
    except AIError as exc:
        _fail(comparison, run, exc, started)
        return

    old_facts = {f.key: f.value for f in VersionFact.objects.filter(version=old_v)}
    new_facts = {f.key: f.value for f in VersionFact.objects.filter(version=new_v)}
    rules = []
    if org_settings.use_routing_rules:
        ensure_default_rules(org)  # first comparison of an org onboarded before routing existed
        rules = load_rules(org)
    outcome = run_pipeline(
        result.changes, old_text=old_v.content_text, new_text=new_v.content_text,
        old_facts=old_facts, new_facts=new_facts, departments=departments,
        rules=rules, guardrails_on=settings.AI_GUARDRAILS_ENABLED,
    )
    drafts, notes = outcome.drafts, outcome.notes

    with transaction.atomic():
        for d in drafts:
            change = Change.objects.create(
                org=org, project=comparison.project, comparison=comparison,
                field_key=d.field_key, field_label=d.field_label, change_type=d.change_type,
                old_value=d.old_value, new_value=d.new_value, evidence_old=d.evidence_old,
                evidence_new=d.evidence_new, evidence_verified=d.evidence_verified, is_inferred=d.is_inferred,
            )
            ChangeImpact.objects.bulk_create([
                ChangeImpact(org=org, change=change, department=imp.department, suggested_action=imp.action,
                             is_inferred=imp.is_inferred, source=imp.source)
                for imp in d.impacts
            ])
        run.status = AIRun.Status.SUCCESS
        run.tokens_in, run.tokens_out = result.tokens_in, result.tokens_out
        run.latency_ms = int((time.monotonic() - started) * 1000)
        run.raw_response = (result.raw or "")[:20000]
        run.validation_notes = notes
        run.guardrail_findings = outcome.findings
        run.save()
        comparison.status = Comparison.Status.SUCCEEDED
        comparison.completed_at = timezone.now()
        comparison.has_warnings = outcome.has_warnings
        comparison.save()
        # Announce completion inside the same transaction: subscribers (alerts) only ever see changes that were
        # really saved, and their rows roll back with this block if anything fails.
        comparison_completed.send(sender=Comparison, comparison=comparison, change_count=len(drafts))
    record(org=org, actor=comparison.requested_by, action="comparison.succeeded", entity=comparison,
           metadata={"changes": len(drafts), "dropped_or_flagged": len(notes), "warnings": outcome.has_warnings})
    if outcome.has_warnings:
        record(org=org, actor=comparison.requested_by, action="comparison.flagged", entity=comparison,
               metadata={"guardrails": sorted({f["guardrail"] for f in outcome.findings if f["severity"] == "warn"})})


def _fail(comparison, run, exc, started):
    log.warning("AI comparison %s failed (%s): %s", comparison.pk, exc.code, exc)
    run.status = exc.run_status
    run.error_detail = str(exc)[:2000]
    run.raw_response = (getattr(exc, "raw", "") or "")[:20000]
    run.tokens_in = getattr(exc, "tokens_in", 0)
    run.tokens_out = getattr(exc, "tokens_out", 0)
    run.latency_ms = int((time.monotonic() - started) * 1000)
    run.save()
    comparison.status = Comparison.Status.FAILED
    comparison.error_code = exc.code
    comparison.error_message = str(exc)[:1000]
    comparison.save()
    record(org=comparison.org, actor=comparison.requested_by, action="comparison.failed", entity=comparison,
           metadata={"code": exc.code})
