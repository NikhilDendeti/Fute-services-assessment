"""
Who gets told what. Called from the receivers in apps/alerts/receivers.py, which react to the domain signals in
apps/changes/signals.py. Every alert is written in the same database transaction as the action that triggers it
(signals are sent synchronously inside it), so a notification can never exist for an action that rolled back, and
never be missing for one that committed. Recipients are always members of the SAME organisation as the action.

  * review_needed -> everyone who can review (permission change.review), except the person who ran the comparison
  * impact        -> members of each affected department when a change is approved
  * decision      -> the person who ran the comparison, when a change is finally approved or rejected
                     (skipped if they already received an impact alert for that change)
"""
from apps.alerts.models import Alert
from apps.rbac.constants import Perm
from apps.rbac.models import Membership


def notify_reviewers(comparison, change_count):
    """A comparison produced pending changes: tell every reviewer that work is waiting."""
    if change_count <= 0:
        return 0
    recipients = (
        Membership.objects.filter(
            org=comparison.org, is_active=True, user__is_active=True,
            role__permissions__code=Perm.CHANGE_REVIEW,
        )
        .exclude(user_id=comparison.requested_by_id)
        .distinct()
    )
    noun = "change" if change_count == 1 else "changes"
    title = f"{change_count} {noun} waiting for review"
    message = (f"{comparison.project.name}: {change_count} {noun} found between "
               f"v{comparison.from_version.version_number} and v{comparison.to_version.version_number}.")
    Alert.objects.bulk_create([
        Alert(org=comparison.org, recipient=m, kind=Alert.Kind.REVIEW_NEEDED, title=title,
              comparison=comparison, message=message[:600])
        for m in recipients
    ])
    return recipients.count()


def notify_departments(change):
    """A change was approved: alert every member of each affected department.
    Returns the set of membership ids that were notified (so the decision alert can skip them)."""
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


def notify_requester(change, decision_label, decided_by, comment, already_notified=()):
    """A change reached its final state: tell whoever ran the comparison (skipping the decider and duplicates)."""
    requester_id = change.comparison.requested_by_id
    if requester_id is None or requester_id == decided_by.pk:
        return 0
    membership = Membership.objects.filter(org=change.org, user_id=requester_id, is_active=True,
                                           user__is_active=True).first()
    if membership is None or membership.pk in already_notified:
        return 0
    who = decided_by.full_name or decided_by.email
    message = f"{who} {decision_label} this change." + (f" Comment: {comment}" if comment else "")
    Alert.objects.create(
        org=change.org, recipient=membership, kind=Alert.Kind.DECISION,
        title=f"{change.field_label} {decision_label}", change=change, message=message[:600],
    )
    return 1
