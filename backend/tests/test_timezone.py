"""Organisation timezone: defaults to IST, validated, exposed to the UI, and defines the daily AI-limit 'day'."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.changes.models import AIRun
from apps.changes.services.compare import org_day_start
from apps.tenancy.models import OrganisationSettings
from tests.conftest import API, PASSWORD, client_for


def _admin():
    from django.contrib.auth import get_user_model
    from apps.rbac.models import Membership, Role
    from apps.tenancy.models import Organisation

    user = get_user_model().objects.create_user("tzadmin@alpha.test", PASSWORD)
    Membership.objects.create(user=user, org=Organisation.objects.get(slug="alpha"),
                              role=Role.objects.get(org__isnull=True, key="org_admin"))
    return client_for("tzadmin@alpha.test")


def test_organisations_default_to_indian_time_and_the_ui_is_told(world):
    me = world["designer"].get(f"{API}/me").json()
    assert me["current"]["org"]["timezone"] == "Asia/Kolkata"


def test_admin_can_change_the_timezone_and_invalid_names_are_refused(world):
    admin = _admin()
    assert admin.patch(f"{API}/org/settings", {"timezone": "Asia/Dubai"}, format="json").status_code == 200
    assert admin.get(f"{API}/org").json()["settings"]["timezone"] == "Asia/Dubai"
    bad = admin.patch(f"{API}/org/settings", {"timezone": "Mars/Phobos"}, format="json")
    assert bad.status_code == 400 and "timezone" in bad.json()["error"]["details"]
    assert admin.get(f"{API}/org").json()["settings"]["timezone"] == "Asia/Dubai"  # unchanged by the bad request


def test_org_day_starts_at_local_midnight_not_utc(world):
    s = OrganisationSettings.objects.get(org__slug="alpha")
    start = org_day_start(s)
    expected = datetime.now(ZoneInfo("Asia/Kolkata")).replace(hour=0, minute=0, second=0, microsecond=0)
    assert start == expected
    assert start.utcoffset() == timedelta(hours=5, minutes=30)
    s.timezone = "UTC"
    assert org_day_start(s).utcoffset() == timedelta(0)


def _upload_text(client, pid, name, text):
    return client.post(f"{API}/projects/{pid}/versions",
                       {"file": SimpleUploadedFile(name, text.encode())}, format="multipart")


def test_daily_ai_limit_resets_at_the_organisations_midnight(world):
    OrganisationSettings.objects.filter(org__slug="alpha").update(daily_ai_limit=1)
    d, pid = world["designer"], world["alpha_project"].id
    for i, facade in enumerate(("limestone", "terracotta", "glass"), start=1):
        _upload_text(d, pid, f"v{i}.txt", f"Project: Cedar Heights (fictional). Entrance facade: {facade}.")
    v = d.get(f"{API}/projects/{pid}/versions").json()

    def compare(a, b):
        return d.post(f"{API}/projects/{pid}/comparisons", {"from_version": v[a]["id"], "to_version": v[b]["id"]},
                      format="json")

    assert compare(0, 1).status_code == 201          # first comparison of the day
    assert compare(1, 2).status_code == 429          # limit of 1 reached
    start = org_day_start(OrganisationSettings.objects.get(org__slug="alpha"))
    AIRun.objects.update(started_at=start - timedelta(seconds=1))   # a run from just before local midnight
    assert compare(1, 2).status_code == 201          # yesterday's run no longer counts: the limit has reset
