"""The notification refactor: behaviour unchanged, `changes` decoupled from `alerts`, events extensible and atomic."""
import inspect
import re

import pytest

from apps.alerts.models import Alert
from apps.changes.models import Change, Comparison, Decision
from apps.changes.services import compare, review
from apps.changes.signals import change_finalised, comparison_completed
from apps.tenancy.models import OrganisationSettings
from tests.conftest import API, client_for


class Spy:
    """A stand-in subscriber (think: a future email or webhook channel). Connected without touching any service."""

    def __init__(self, signal, sender):
        self.calls = []
        self.signal = signal
        signal.connect(self, sender=sender, weak=False, dispatch_uid=f"spy-{id(self)}")

    def __call__(self, sender, **kwargs):
        self.calls.append(kwargs)

    def disconnect(self, sender):
        self.signal.disconnect(self, sender=sender, dispatch_uid=f"spy-{id(self)}")


@pytest.fixture
def spies():
    created = [Spy(comparison_completed, Comparison), Spy(change_finalised, Change)]
    yield created
    created[0].disconnect(Comparison)
    created[1].disconnect(Change)


def _pending(world):
    return {c["field_label"]: c for c in world["reviewer"].get(f"{API}/changes?status=pending").json()["results"]}


def _decide(client, change, verb, comment="ok"):
    return client.post(f"{API}/changes/{change['id']}/{verb}", {"comment": comment}, format="json")


# --- decoupling ---------------------------------------------------------------------------------------------------

def test_the_changes_services_do_not_know_the_alerts_app_exists():
    for module in (compare, review):
        source = inspect.getsource(module)
        assert not re.search(r"^\s*(from|import)\s+apps\.alerts", source, re.MULTILINE), module.__name__


def test_receivers_are_connected_once():
    assert comparison_completed.has_listeners(Comparison) and change_finalised.has_listeners(Change)
    assert len(comparison_completed._live_receivers(Comparison)[0]) == 1  # dispatch_uid prevents double connection


# --- the events carry the right context -----------------------------------------------------------------------------

def test_comparison_completed_is_sent_once_with_the_comparison_and_change_count(world, spies):
    from tests.conftest import upload

    pid = world["alpha_project"].id
    upload(world["designer"], pid, "alpha_project_a_v1.txt")
    upload(world["designer"], pid, "alpha_project_a_v2.txt")
    v = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    world["designer"].post(f"{API}/projects/{pid}/comparisons", {"from_version": v[0]["id"], "to_version": v[1]["id"]},
                           format="json")
    (call,) = spies[0].calls
    assert call["change_count"] == 3 and isinstance(call["comparison"], Comparison)
    assert call["comparison"].requested_by.email == "designer@alpha.test"
    # a cached re-run is not a new completion
    world["designer"].post(f"{API}/projects/{pid}/comparisons", {"from_version": v[0]["id"], "to_version": v[1]["id"]},
                           format="json")
    assert len(spies[0].calls) == 1


def test_change_finalised_carries_who_decided_and_why(compared, spies):
    world, _ = compared
    club = _pending(world)["Clubhouse area"]
    _decide(world["reviewer"], club, "reject", "Needs design confirmation")
    (call,) = spies[1].calls
    assert call["change"].status == "rejected" and call["comment"] == "Needs design confirmation"
    assert call["decided_by"].email == "reviewer@alpha.test"


def test_a_partial_approval_publishes_nothing_until_the_change_is_final(compared, spies):
    world, _ = compared
    OrganisationSettings.objects.filter(org__slug="alpha").update(required_approvals=2)
    gallery = _pending(world)["Sales gallery opening"]
    _decide(world["reviewer"], gallery, "approve")
    assert spies[1].calls == []                                  # first of two approvals: still pending
    _decide(client_for("orgadmin@alpha.test"), gallery, "approve")
    assert len(spies[1].calls) == 1 and spies[1].calls[0]["change"].status == "approved"


def test_rejected_decisions_that_fail_validation_publish_nothing(compared, spies):
    world, _ = compared
    club = _pending(world)["Clubhouse area"]
    assert _decide(world["reviewer"], club, "reject", "").status_code == 422  # comment required
    assert spies[1].calls == []


# --- extensibility ---------------------------------------------------------------------------------------------------

def test_a_second_subscriber_sees_every_event_without_changing_the_services(compared, spies):
    """Adding another channel is only a new receiver: it works alongside the alerts and the alerts still fire."""
    world, _ = compared
    facade = _pending(world)["Entrance facade"]
    _decide(world["reviewer"], facade, "approve")
    assert len(spies[1].calls) == 1
    assert Alert.objects.filter(change_id=facade["id"], kind="impact").exists()  # the built-in subscriber still ran


# --- atomicity is preserved -------------------------------------------------------------------------------------------

def test_a_failing_subscriber_rolls_the_whole_decision_back(compared):
    world, _ = compared
    club = _pending(world)["Clubhouse area"]

    def broken(sender, **kwargs):
        raise RuntimeError("subscriber failure")

    change_finalised.connect(broken, sender=Change, weak=False, dispatch_uid="test-broken")
    try:
        with pytest.raises(RuntimeError):
            _decide(world["reviewer"], club, "reject", "No")
    finally:
        change_finalised.disconnect(broken, sender=Change, dispatch_uid="test-broken")
    # nothing half-applied: still pending, no decision row, no alerts for it
    assert Change.objects.get(pk=club["id"]).status == "pending"
    assert not Decision.objects.filter(change_id=club["id"]).exists()
    assert not Alert.objects.filter(change_id=club["id"]).exists()
    # and the change can still be decided normally afterwards
    assert _decide(world["reviewer"], club, "reject", "No").status_code == 200
