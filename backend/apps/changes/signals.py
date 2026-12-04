"""
Domain events published by the changes app.

The services announce WHAT happened; other apps decide what to do about it. Notifications (apps/alerts) subscribe
here, so `changes` never imports `alerts`, and a new channel (email, Slack, webhook) is just one more receiver.

Rules that keep the old guarantees intact:
  * Signals are dispatched with `.send()` (never `.send_robust()`), SYNCHRONOUSLY and INSIDE the caller's database
    transaction. A receiver that fails therefore rolls the whole action back, and a receiver's rows are committed
    with the action or not at all (no alert for a rolled-back approval, none missing for a committed one).
  * They are published explicitly by the service layer (not by model post_save), so receivers get the business
    context that a saved row does not carry (who decided, their comment, whether the outcome is final).
"""
from django.dispatch import Signal

# Sent by changes.services.compare.execute() once a comparison and its changes are saved.
# Provides: comparison (Comparison), change_count (int, may be 0).
comparison_completed = Signal()

# Sent by changes.services.review.decide_change() when a change reaches a FINAL status (approved or rejected).
# Not sent for a partial approval when several approvals are required.
# Provides: change (Change, with its final status), decided_by (User), comment (str).
change_finalised = Signal()
