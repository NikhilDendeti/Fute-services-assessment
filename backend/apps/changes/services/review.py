"""
The ONLY code path that can approve or reject a change. Runs in one transaction with a row lock,
so concurrent or repeated decisions cannot double-apply or bypass the rules.
"""
from django.db import transaction
from django.utils import timezone

from apps.alerts.models import Alert
from apps.alerts.notify import notify_requester
from apps.api.errors import ServiceError
from apps.audit.models import record
from apps.changes.models import Change, Comparison, Decision
from apps.rbac.constants import Perm
from apps.rbac.models import Membership
from apps.tenancy.services import get_org_settings


def decide_change(*, membership, change_id, decision, comment="", request=None):
    org = membership.org
    # Defence in depth: the view already checked this, the service enforces it again.
    if not membership.has_perm(Perm.CHANGE_REVIEW):
        raise ServiceError("forbidden", "You are not allowed to review changes.", 403)
    if decision not in (Decision.Choice.APPROVE, Decision.Choice.REJECT):
        raise ServiceError("invalid_decision", "Decision must be 'approve' or 'reject'.", 422)

    org_settings = get_org_settings(org)
    comment = (comment or "").strip()
    if not comment and (decision == Decision.Choice.REJECT or org_settings.require_review_comment):
        raise ServiceError("comment_required", "A comment is required for this decision.", 422)

    with transaction.atomic():
        change = (
            Change.objects.for_org(org).select_for_update().select_related("comparison")
            .filter(pk=change_id).first()
        )
        if change is None:
            raise ServiceError("not_found", "Change not found.", 404)
        if change.status != Change.Status.PENDING:
            raise ServiceError("already_decided", f"This change is already {change.status}.", 409)
        if change.comparison.status != Comparison.Status.SUCCEEDED:
            raise ServiceError("comparison_not_ready", "The comparison is not in a succeeded state.", 409)
        if org_settings.ban_self_approval and change.comparison.requested_by_id == membership.user_id:
            raise ServiceError("self_approval_forbidden",
                               "You cannot review a change from a comparison you requested.", 403)
        if Decision.objects.for_org(org).filter(change=change, decided_by=membership.user).exists():
            raise ServiceError("already_decided_by_you", "You have already reviewed this change.", 409)

        Decision.objects.create(org=org, change=change, decided_by=membership.user, decision=decision, comment=comment)

        impact_recipients = set()
        if decision == Decision.Choice.REJECT:
            _finalise(change, Change.Status.REJECTED)
        else:
            approvals = Decision.objects.for_org(org).filter(change=change, decision=Decision.Choice.APPROVE).count()
            if approvals >= org_settings.required_approvals:
                _finalise(change, Change.Status.APPROVED)
                impact_recipients = _create_alerts(change)

        if change.status != Change.Status.PENDING:  # final outcome: tell whoever ran the comparison
            notify_requester(change, change.status, membership.user, comment, already_notified=impact_recipients)

        record(org=org, actor=membership.user, action=f"change.{change.status}", entity=change,
               metadata={"field": change.field_key, "status": change.status, "comment": comment[:200]},
               request=request)
    return change


def _finalise(change, status):
    change.status = status
    change.decided_at = timezone.now()
    change.save(update_fields=["status", "decided_at"])


def _create_alerts(change):
    """Alert every member of each affected department. Returns the set of membership ids that were notified."""
    alerts = []
    for impact in change.impacts.select_related("department"):
        recipients = Membership.objects.filter(
            org=change.org, is_active=True, department=impact.department, user__is_active=True
        )
        message = f"{change.field_label}: {change.old_value or '—'} → {change.new_value or '—'}. {impact.suggested_action}"
        alerts += [
            Alert(org=change.org, recipient=m, kind=Alert.Kind.IMPACT, change=change, impact=impact,
                  message=message[:600])
            for m in recipients
        ]
    Alert.objects.bulk_create(alerts)
    return {a.recipient_id for a in alerts}
