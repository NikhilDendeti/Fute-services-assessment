"""AI parsing/validation, failure handling + retry, and invalid file handling."""
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.changes.ai import client as ai_client_module
from apps.changes.ai.client import FakeAIClient
from apps.changes.ai.schema import AIChange, AIImpact
from apps.changes.models import AIRun, Change
from apps.projects.services.parsing import extract_facts
from tests.conftest import API, SEED, upload


def _compare(world, versions=None):
    pid = world["alpha_project"].id
    upload(world["designer"], pid, "alpha_project_a_v1.txt")
    upload(world["designer"], pid, "alpha_project_a_v2.txt")
    v = world["designer"].get(f"{API}/projects/{pid}/versions").json()
    return world["designer"].post(f"{API}/projects/{pid}/comparisons",
                                  {"from_version": v[0]["id"], "to_version": v[1]["id"]}, format="json")


def test_fact_extraction_from_sample_document():
    text = (SEED / "sample_data" / "alpha_project_a_v1.txt").read_text(encoding="utf-8")
    facts = {k: v for k, _, v in extract_facts(text)}
    assert facts["entrance_facade"] == "limestone"
    assert facts["clubhouse_area"] == "1,200 sqm"
    assert facts["sales_gallery_opening"] == "15 March 2027"


def test_ai_timeout_is_handled_and_retry_succeeds_without_duplicates(world, monkeypatch):
    fake = FakeAIClient(error="timeout")
    monkeypatch.setattr(ai_client_module, "get_ai_client", lambda: fake)
    res = _compare(world)
    body = res.json()
    assert res.status_code == 201 and body["status"] == "failed" and body["error_code"] == "ai_timeout"
    assert Change.objects.count() == 0  # pending state preserved, nothing half-written

    fake.error = None  # AI recovers
    retry = world["designer"].post(f"{API}/comparisons/{body['id']}/retry")
    assert retry.status_code == 200 and retry.json()["status"] == "succeeded"
    assert retry.json()["attempt_count"] == 2
    assert Change.objects.count() == 3
    runs = list(AIRun.objects.order_by("attempt_no").values_list("status", flat=True))
    assert runs == ["timeout", "success"]


def test_invalid_ai_output_and_provider_error_do_not_crash(world, monkeypatch):
    for mode, code in (("invalid", "ai_invalid_output"), ("provider", "ai_provider_error")):
        monkeypatch.setattr(ai_client_module, "get_ai_client", lambda mode=mode: FakeAIClient(error=mode))
        res = _compare(world)
        assert res.status_code in (200, 201) and res.json()["error_code"] == code
        from apps.changes.models import Comparison
        Comparison.objects.all().delete()  # reset for the next mode (versions are re-uploaded, new numbers)


def test_ai_inventing_changes_is_caught(world, monkeypatch):
    invented = [
        # unchanged field reported as changed -> must be dropped
        AIChange(field_label="Apartment mix", change_type="modified", old_value="2 and 3 BHK", new_value="3 BHK only",
                 evidence_old="Apartment mix: 2 and 3 BHK", evidence_new="Apartment mix: 3 BHK only",
                 impacts=[AIImpact(department="sales", suggested_action="Update unit mix")]),
        # real values but a fabricated quote + unknown field + unknown department -> kept only as 'inferred',
        # bad impact dropped
        AIChange(field_label="Developer brand", change_type="added", new_value="Cedar Heights",
                 evidence_new="Developer brand: Cedar Heights is the developer",
                 impacts=[AIImpact(department="legal", suggested_action="Check permits"),
                          AIImpact(department="marketing", suggested_action="Announce")]),
    ]
    monkeypatch.setattr(ai_client_module, "get_ai_client", lambda: FakeAIClient(extra=invented))
    body = _compare(world).json()
    assert body["status"] == "succeeded"

    labels = set(Change.objects.values_list("field_label", flat=True))
    assert "Apartment mix" not in labels  # invented change dropped
    pool = Change.objects.get(field_label="Developer brand")
    assert pool.is_inferred and not pool.evidence_verified
    assert list(pool.impacts.values_list("department__key", flat=True)) == ["marketing"]  # 'legal' not an org dept
    notes = AIRun.objects.get().validation_notes
    assert any(n["field"] == "Apartment mix" and n["action"] == "dropped" for n in notes)


def test_invalid_files_are_rejected_with_422_not_500(world):
    pid = world["alpha_project"].id
    d = world["designer"]

    def post(name, data):
        return d.post(f"{API}/projects/{pid}/versions",
                      {"file": SimpleUploadedFile(name, data)}, format="multipart")

    assert post("empty.txt", b"").status_code == 422
    assert post("notes.docx", b"hello world, this is long enough").status_code == 422
    assert post("bad.txt", b"\xff\xfe\x00\x01 not utf8 \xff\xff\xfa").status_code == 422
    assert post("fake.pdf", b"this is not a pdf").status_code == 422
    assert post("big.txt", b"a" * (513 * 1024)).status_code == 422
    assert d.post(f"{API}/projects/{pid}/versions", {}, format="multipart").status_code == 422


def test_daily_ai_quota_is_enforced(world, monkeypatch):
    from apps.tenancy.models import OrganisationSettings
    OrganisationSettings.objects.filter(org__slug="alpha").update(daily_ai_limit=1)
    monkeypatch.setattr(ai_client_module, "get_ai_client", lambda: FakeAIClient(error="timeout"))
    first = _compare(world).json()
    assert first["status"] == "failed"
    retry = world["designer"].post(f"{API}/comparisons/{first['id']}/retry")
    assert retry.status_code == 429
