"""Subscribers to the changes app's domain signals. Connected in AlertsConfig.ready()."""
from django.dispatch import receiver

from apps.alerts import notify
from apps.changes.models import Change, Comparison
from apps.changes.signals import change_finalised, comparison_completed


@receiver(comparison_completed, sender=Comparison, dispatch_uid="alerts.comparison_completed")
def on_comparison_completed(sender, comparison, change_count, **kwargs):
    """Changes are waiting: tell the reviewers (nobody if the comparison found no changes)."""
    notify.notify_reviewers(comparison, change_count)


@receiver(change_finalised, sender=Change, dispatch_uid="alerts.change_finalised")
def on_change_finalised(sender, change, decided_by, comment, **kwargs):
    """A change reached a final status. Both alerts live in ONE receiver so the dedupe rule is local to this app:
    the department alert goes out first, and the uploader's decision alert skips anyone it already reached."""
    notified = notify.notify_departments(change) if change.status == Change.Status.APPROVED else set()
    notify.notify_requester(change, change.status, decided_by, comment, already_notified=notified)
