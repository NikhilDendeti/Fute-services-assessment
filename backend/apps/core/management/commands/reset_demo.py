"""Wipe tenant data and re-seed the Alpha/Beta demo so the live demo can be repeated from scratch."""
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.core.onboarding import onboard_org
from apps.projects.models import Project
from apps.projects.services.versions import create_version
from apps.rbac.seed import seed_rbac

ROOT = Path(settings.BASE_DIR).parent


class Command(BaseCommand):
    help = "Flush all data and seed demo orgs (alpha, beta) + test accounts + Beta Project B v1."

    def add_arguments(self, parser):
        parser.add_argument("--password", default=None, help="Shared password for demo users (default: random).")

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts.get("password"):
            self.stdout.write("Note: DEBUG is off; pass --password to choose the demo password explicitly.")
        call_command("flush", interactive=False, verbosity=0)
        seed_rbac()
        password = opts["password"] or secrets.token_urlsafe(10)
        creds = {}
        for org_file in sorted((ROOT / "config" / "orgs").glob("*.yaml")):
            _, new = onboard_org(org_file, password)
            creds.update(new)

        beta_file = ROOT / "sample_data" / "beta_project_b_v1.txt"
        if beta_file.exists():
            User = get_user_model()
            project = Project.objects.get(org__slug="beta", code="B")
            user = User.objects.get(email="reviewer@beta.test")
            create_version(project=project, user=user,
                           uploaded_file=SimpleUploadedFile("beta_project_b_v1.txt", beta_file.read_bytes()))

        self.stdout.write(self.style.SUCCESS("Demo data ready. Test accounts (shared password below):"))
        for email in creds:
            self.stdout.write(f"  {email}")
        self.stdout.write(f"  password: {password}")
