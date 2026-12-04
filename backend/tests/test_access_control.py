"""Access control: organisation isolation (404) and role permissions (403), enforced server-side."""
import pytest
from rest_framework.test import APIClient

from tests.conftest import API


def test_unauthenticated_is_401(db):
    assert APIClient().get(f"{API}/projects").status_code == 401


def test_beta_reviewer_cannot_reach_alpha_project_by_url(world):
    pid = world["alpha_project"].id
    beta = world["beta_reviewer"]
    assert beta.get(f"{API}/projects/{pid}").status_code == 404
    assert beta.get(f"{API}/projects/{pid}/versions").status_code == 404
    assert beta.get(f"{API}/projects/{pid}/current-state").status_code == 404
    # ...and Beta's own list never contains Alpha data
    ids = [p["id"] for p in beta.get(f"{API}/projects").json()["results"]]
    assert str(pid) not in ids and str(world["beta_project"].id) in ids


def test_non_reviewer_cannot_approve(compared):
    world, comparison = compared
    change = world["reviewer"].get(f"{API}/changes?status=pending").json()["results"][0]
    for who in ("designer", "marketing"):
        res = world[who].post(f"{API}/changes/{change['id']}/approve", {"comment": "x"}, format="json")
        assert res.status_code == 403, who
    # the change is untouched
    assert world["reviewer"].get(f"{API}/changes/{change['id']}").json()["status"] == "pending"


def test_marketing_cannot_see_pending_changes(compared):
    world, _ = compared
    change = world["reviewer"].get(f"{API}/changes?status=pending").json()["results"][0]
    assert world["marketing"].get(f"{API}/changes?status=pending").status_code == 403
    assert world["marketing"].get(f"{API}/changes/{change['id']}").status_code == 404  # existence not revealed


def test_beta_cannot_touch_alpha_changes_or_comparisons(compared):
    world, comparison = compared
    beta = world["beta_reviewer"]
    change = world["reviewer"].get(f"{API}/changes?status=pending").json()["results"][0]
    assert beta.get(f"{API}/changes/{change['id']}").status_code == 404
    assert beta.post(f"{API}/changes/{change['id']}/approve", {"comment": "x"}, format="json").status_code == 404
    assert beta.get(f"{API}/comparisons/{comparison['id']}").status_code == 404
    assert beta.get(f"{API}/comparisons/{comparison['id']}/runs").status_code == 404
    assert beta.post(f"{API}/comparisons/{comparison['id']}/retry").status_code == 403  # no comparison.run
    assert world["designer"].post(f"{API}/comparisons/{comparison['id']}/retry").status_code == 409  # already ok
    assert beta.get(f"{API}/feed").json()["results"] == []


@pytest.mark.parametrize("path", ["org/members", "org/roles", "org/permissions", "audit-logs"])
def test_admin_endpoints_forbidden_for_non_admins(world, path):
    for who in ("designer", "reviewer", "marketing"):
        assert world[who].get(f"{API}/{path}").status_code == 403, (who, path)


def test_cannot_choose_foreign_org_via_header(world):
    res = world["beta_reviewer"].get(f"{API}/projects", HTTP_X_ORG_SLUG="alpha")
    assert res.status_code == 403
