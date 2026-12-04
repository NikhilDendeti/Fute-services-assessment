from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.core.onboarding import onboard_org
from apps.projects.models import Project
from apps.rbac.seed import seed_rbac

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "test-pass-12345"
API = "/api/v1"


def client_for(email):
    client = APIClient()
    assert client.login(username=email, password=PASSWORD), f"login failed for {email}"
    return client


def upload(client, project_id, filename):
    path = ROOT / "sample_data" / filename
    f = SimpleUploadedFile(filename, path.read_bytes(), content_type="text/plain")
    return client.post(f"{API}/projects/{project_id}/versions", {"file": f}, format="multipart")


@pytest.fixture
def world(db):
    """Seeds RBAC and onboards alpha + beta from the real YAML files (same path as production onboarding)."""
    seed_rbac()
    for org_file in sorted((ROOT / "config" / "orgs").glob("*.yaml")):
        onboard_org(org_file, PASSWORD)
    return {
        "alpha_project": Project.objects.get(org__slug="alpha", code="A"),
        "beta_project": Project.objects.get(org__slug="beta", code="B"),
        "designer": client_for("designer@alpha.test"),
        "reviewer": client_for("reviewer@alpha.test"),
        "marketing": client_for("marketing@alpha.test"),
        "beta_reviewer": client_for("reviewer@beta.test"),
    }


@pytest.fixture
def compared(world):
    """Alpha v1 + v2 uploaded and compared with the (fake) AI. Returns (world, comparison_json)."""
    pid = world["alpha_project"].id
    assert upload(world["designer"], pid, "alpha_project_a_v1.txt").status_code == 201
    v2 = upload(world["designer"], pid, "alpha_project_a_v2.txt")
    assert v2.status_code == 201
    versions = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    res = world["designer"].post(
        f"{API}/projects/{pid}/comparisons",
        {"from_version": versions[0]["id"], "to_version": versions[1]["id"]}, format="json")
    assert res.status_code == 201, res.content
    return world, res.json()
