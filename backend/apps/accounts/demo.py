"""
One-click sign-in for the demo accounts. Off unless DEMO_LOGIN_ENABLED=true AND DEMO_PASSWORD is set.
The password never leaves the server: the browser only says WHICH demo account to open, and only accounts that are
listed in the seed organisation files can be opened this way. Real users always go through the normal login.
"""
from pathlib import Path

import yaml
from django.conf import settings

from apps.accounts.models import User
from apps.rbac.models import Membership

SEED_ORGS = Path(settings.BASE_DIR) / "seed" / "orgs"


def demo_enabled():
    return bool(settings.DEMO_LOGIN_ENABLED and settings.DEMO_PASSWORD)


def demo_accounts():
    """Seeded members that still exist and are active, in file order: [{email, name, org, org_name, role, role_name}]."""
    if not demo_enabled():
        return []
    accounts = []
    for path in sorted(SEED_ORGS.glob("*.yaml")):
        spec = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        for member in spec.get("members", []):
            email = member["email"].lower()
            membership = (Membership.objects.filter(user__email=email, user__is_active=True, is_active=True,
                                                    org__slug=spec["slug"], org__is_active=True)
                          .select_related("role", "org").first())
            if membership:
                accounts.append({"email": email, "name": member.get("full_name", ""), "org": spec["slug"],
                                 "org_name": membership.org.name, "role": membership.role.key,
                                 "role_name": membership.role.name})
    return accounts


def is_demo_account(email):
    return any(a["email"] == (email or "").lower() for a in demo_accounts())


def demo_user(email):
    return User.objects.filter(email=email.lower()).first()
