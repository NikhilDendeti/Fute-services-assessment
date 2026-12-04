"""Who is notified, about what, and exactly once. Notifications are same-transaction, per-recipient, per-org."""
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.alerts.models import Alert
from apps.changes.ai import client as ai_client_module
from apps.changes.ai.client import FakeAIClient
from apps.tenancy.models import OrganisationSettings
from tests.conftest import API, upload

DOC = "Project: Cedar Heights (fictional). Entrance facade: {f}. Clubhouse area: 1,200 sqm."


def _alerts(client, kind=None):
    results = client.get(f"{API}/alerts?page_size=100").json()["results"]
    return [a for a in results if kind is None or a["kind"] == kind]


def _pending(world):
    return {c["field_label"]: c for c in world["reviewer"].get(f"{API}/changes?status=pending").json()["results"]}


def _decide(client, change, verb, comment="Looks right"):
    return client.post(f"{API}/changes/{change['id']}/{verb}", {"comment": comment}, format="json")


# --- review_needed -----------------------------------------------------------------------------------------

def test_reviewers_are_told_once_when_a_comparison_produces_changes(compared):
    world, comparison = compared
    for who in ("reviewer",):
        alerts = _alerts(world[who], "review_needed")
        assert len(alerts) == 1
        assert alerts[0]["title"] == "3 changes waiting for review"
        assert alerts[0]["href"] == f"/review?comparison={comparison['id']}"
        assert "Cedar Heights" in alerts[0]["message"] and "v1" in alerts[0]["message"]
    # the person who ran the comparison, and people who cannot review, are not told
    assert _alerts(world["designer"], "review_needed") == []
    assert _alerts(world["marketing"], "review_needed") == []
    assert _alerts(world["beta_reviewer"]) == []  # other organisation: never


def test_rerunning_a_cached_comparison_does_not_notify_again(compared):
    world, comparison = compared
    pid = world["alpha_project"].id
    versions = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    world["designer"].post(f"{API}/projects/{pid}/comparisons",
                           {"from_version": versions[0]["id"], "to_version": versions[1]["id"]}, format="json")
    assert len(_alerts(world["reviewer"], "review_needed")) == 1


def test_failed_attempts_notify_nobody_and_the_successful_retry_notifies_once(world, monkeypatch):
    fake = FakeAIClient(error="timeout")
    monkeypatch.setattr(ai_client_module, "get_ai_client", lambda: fake)
    pid = world["alpha_project"].id
    upload(world["designer"], pid, "alpha_project_a_v1.txt")
    upload(world["designer"], pid, "alpha_project_a_v2.txt")
    v = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    failed = world["designer"].post(f"{API}/projects/{pid}/comparisons",
                                    {"from_version": v[0]["id"], "to_version": v[1]["id"]}, format="json").json()
    assert failed["status"] == "failed" and _alerts(world["reviewer"]) == []
    fake.error = None
    assert world["designer"].post(f"{API}/comparisons/{failed['id']}/retry").json()["status"] == "succeeded"
    assert len(_alerts(world["reviewer"], "review_needed")) == 1


def test_a_comparison_with_no_changes_notifies_nobody(world):
    pid = world["alpha_project"].id
    for name in ("same_1.txt", "same_2.txt"):
        world["designer"].post(f"{API}/projects/{pid}/versions",
                               {"file": SimpleUploadedFile(name, DOC.format(f="limestone").encode())}, format="multipart")
    v = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    res = world["designer"].post(f"{API}/projects/{pid}/comparisons",
                                 {"from_version": v[0]["id"], "to_version": v[1]["id"]}, format="json").json()
    assert res["status"] == "succeeded" and res["change_count"] == 0
    assert _alerts(world["reviewer"]) == []


# --- decision -> the person who ran the comparison ------------------------------------------------------------

def test_the_uploader_is_told_when_a_change_is_rejected_with_the_reason(compared):
    world, _ = compared
    club = _pending(world)["Clubhouse area"]
    assert _decide(world["reviewer"], club, "reject", "Needs design confirmation").status_code == 200
    alerts = _alerts(world["designer"], "decision")
    assert len(alerts) == 1
    assert alerts[0]["title"] == "Clubhouse area rejected"
    assert "Needs design confirmation" in alerts[0]["message"] and "Alpha Reviewer" in alerts[0]["message"]
    assert alerts[0]["href"] == f"/changes/{club['id']}"
    assert _alerts(world["reviewer"], "decision") == []  # the decider is not told about their own decision


def test_the_uploader_is_told_about_an_approval_when_no_department_alert_reaches_them(compared):
    world, _ = compared
    gallery = _pending(world)["Sales gallery opening"]  # fake AI: sales + marketing, the designer is in design
    _decide(world["reviewer"], gallery, "approve")
    decision = _alerts(world["designer"], "decision")
    assert len(decision) == 1 and decision[0]["title"] == "Sales gallery opening approved"
    assert len(_alerts(world["marketing"], "impact")) == 1  # the affected department is still alerted


def test_no_duplicate_when_the_uploader_is_already_in_an_affected_department(compared):
    world, _ = compared
    facade = _pending(world)["Entrance facade"]  # fake AI: design + marketing; the designer is in design
    _decide(world["reviewer"], facade, "approve")
    mine = [a for a in _alerts(world["designer"]) if a["href"] == f"/changes/{facade['id']}"]
    assert [a["kind"] for a in mine] == ["impact"]  # one alert, not impact + decision


def test_a_partial_approval_does_not_notify_until_the_change_is_final(compared):
    world, _ = compared
    OrganisationSettings.objects.filter(org__slug="alpha").update(required_approvals=2)
    from tests.conftest import client_for
    admin_client = client_for("orgadmin@alpha.test")
    gallery = _pending(world)["Sales gallery opening"]
    _decide(world["reviewer"], gallery, "approve")
    assert world["marketing"].get(f"{API}/alerts/unread-count").json()["unread"] == 0
    assert _alerts(world["designer"], "decision") == []
    _decide(admin_client, gallery, "approve")  # second approval makes it final
    assert len(_alerts(world["marketing"], "impact")) == 1
    assert len(_alerts(world["designer"], "decision")) == 1


# --- privacy -------------------------------------------------------------------------------------------------

def test_alerts_are_private_to_their_recipient(compared):
    world, _ = compared
    alert = _alerts(world["reviewer"], "review_needed")[0]
    assert world["marketing"].post(f"{API}/alerts/{alert['id']}/read").status_code == 404
    assert world["beta_reviewer"].post(f"{API}/alerts/{alert['id']}/read").status_code == 404
    assert world["reviewer"].post(f"{API}/alerts/{alert['id']}/read").status_code == 200
    assert Alert.objects.get(pk=alert["id"]).read_at is not None
