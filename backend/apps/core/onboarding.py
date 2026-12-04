"""Onboard an organisation from a YAML file. Idempotent: re-running updates instead of duplicating."""
import secrets
from pathlib import Path

import yaml
from django.contrib.auth import get_user_model
from django.db import transaction

from apps.projects.models import Project
from apps.rbac.models import Membership, Role
from apps.tenancy.models import Department, Organisation, OrganisationSettings, RoutingRule
from apps.tenancy.services import ensure_default_rules

User = get_user_model()


def onboard_org(path, default_password=None):
    """Returns (org, credentials) where credentials = {email: password} for NEWLY created users only."""
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    created_creds = {}
    with transaction.atomic():
        org, _ = Organisation.objects.update_or_create(slug=spec["slug"], defaults={"name": spec["name"]})
        OrganisationSettings.objects.update_or_create(org=org, defaults=spec.get("settings", {}))

        depts = {}
        for d in spec.get("departments", []):
            dept, _ = Department.objects.update_or_create(org=org, key=d["key"], defaults={"name": d["name"]})
            depts[d["key"]] = dept

        for m in spec.get("members", []):
            role = Role.objects.get(org__isnull=True, key=m["role"])
            user = User.objects.filter(email=m["email"].lower()).first()
            if user is None:
                password = default_password or secrets.token_urlsafe(12)
                user = User.objects.create_user(m["email"], password, full_name=m.get("full_name", ""))
                created_creds[user.email] = password
            Membership.objects.update_or_create(
                user=user, org=org,
                defaults={"role": role, "department": depts.get(m.get("department")), "is_active": True},
            )

        for p in spec.get("projects", []):
            Project.objects.update_or_create(org=org, code=p["code"],
                                             defaults={"name": p["name"], "description": p.get("description", "")})
        for spec_rule in spec.get("routing_rules", []):  # additive: never deletes rules an admin created in the app
            for keyword in spec_rule["keywords"]:
                RoutingRule.objects.get_or_create(
                    org=org, department=depts[spec_rule["department"]], keyword=keyword.strip().casefold(),
                    defaults={"action_template": spec_rule.get("action", "")})
        ensure_default_rules(org)
    return org, created_creds
