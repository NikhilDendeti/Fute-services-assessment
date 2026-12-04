"""End-to-end workflow: upload -> AI comparison -> pending -> approve/reject -> feed, current state, alerts."""
from tests.conftest import API, upload


def _pending(client):
    return client.get(f"{API}/changes?status=pending").json()["results"]


def test_full_review_workflow(compared):
    world, comparison = compared
    assert comparison["status"] == "succeeded"

    pending = {c["field_label"]: c for c in _pending(world["reviewer"])}
    # exactly the three real differences; the unchanged apartment mix must NOT be reported
    assert set(pending) == {"Entrance facade", "Clubhouse area", "Sales gallery opening"}
    facade = pending["Entrance facade"]
    assert (facade["old_value"], facade["new_value"]) == ("limestone", "terracotta")
    assert facade["evidence_verified"] is True

    # nothing is visible / current until approved
    assert world["marketing"].get(f"{API}/feed").json()["results"] == []
    state = world["marketing"].get(f"{API}/projects/{world['alpha_project'].id}/current-state").json()["state"]
    assert {s["key"]: s["value"] for s in state}["entrance_facade"] == "limestone"

    # rejecting needs a comment
    res = world["reviewer"].post(f"{API}/changes/{facade['id']}/reject", {}, format="json")
    assert res.status_code == 422

    # approve facade
    res = world["reviewer"].post(f"{API}/changes/{facade['id']}/approve", {"comment": "Confirmed with design"},
                                 format="json")
    assert res.status_code == 200 and res.json()["status"] == "approved"

    # decision history is kept; a second decision is refused
    history = world["reviewer"].get(f"{API}/changes/{facade['id']}/decisions").json()
    assert [d["decision"] for d in history] == ["approve"] and history[0]["comment"] == "Confirmed with design"
    again = world["reviewer"].post(f"{API}/changes/{facade['id']}/approve", {"comment": "again"}, format="json")
    assert again.status_code == 409

    # reject clubhouse area with a comment
    club = pending["Clubhouse area"]
    res = world["reviewer"].post(f"{API}/changes/{club['id']}/reject", {"comment": "Not final"}, format="json")
    assert res.json()["status"] == "rejected"

    # feed shows only the approved change; marketing got an alert for it
    feed = world["marketing"].get(f"{API}/feed").json()["results"]
    assert [c["field_label"] for c in feed] == ["Entrance facade"]
    alerts = world["marketing"].get(f"{API}/alerts?unread=true").json()["results"]
    assert len(alerts) == 1 and "terracotta" in alerts[0]["message"]
    assert world["marketing"].get(f"{API}/alerts/unread-count").json()["unread"] == 1
    assert world["marketing"].post(f"{API}/alerts/{alerts[0]['id']}/read").status_code == 200
    assert world["marketing"].get(f"{API}/alerts/unread-count").json()["unread"] == 0

    # current state: approved facade applied, rejected clubhouse area still the baseline
    state = {s["key"]: s["value"] for s in world["marketing"].get(
        f"{API}/projects/{world['alpha_project'].id}/current-state").json()["state"]}
    assert state["entrance_facade"] == "terracotta" and state["clubhouse_area"] == "1,200 sqm"

    # audit trail exists for admins' later use
    from apps.audit.models import AuditLog
    assert AuditLog.objects.filter(action="change.approved").exists()
    assert AuditLog.objects.filter(action="change.rejected").exists()  # regression: used to be "change.rejectd"


def test_version_numbers_increment_and_old_versions_are_kept(world):
    pid = world["alpha_project"].id
    upload(world["designer"], pid, "alpha_project_a_v1.txt")
    upload(world["designer"], pid, "alpha_project_a_v2.txt")
    versions = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    assert [v["version_number"] for v in versions] == [1, 2]
    v1 = world["designer"].get(f"{API}/versions/{versions[0]['id']}").json()
    assert "limestone" in v1["content_text"]  # v1 not overwritten
    assert any(f["key"] == "entrance_facade" for f in v1["facts"])


def test_only_designers_can_upload(world):
    pid = world["alpha_project"].id
    assert upload(world["marketing"], pid, "alpha_project_a_v1.txt").status_code == 403
    assert upload(world["reviewer"], pid, "alpha_project_a_v1.txt").status_code == 403
