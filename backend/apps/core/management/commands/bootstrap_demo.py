"""Idempotent first-deploy seeding. Unlike reset_demo this NEVER deletes data, so it is safe on every start."""
import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError

from apps.core.onboarding import onboard_org
from apps.projects.models import DocumentVersion, Project
from apps.projects.services.versions import create_version
from apps.rbac.seed import seed_rbac

ROOT = Path(settings.BASE_DIR).parent  # repo root locally; "/" in the Docker image (config/ and sample_data/ live there)


class Command(BaseCommand):
    help = "Seed roles, the Alpha/Beta organisations and Beta's v1 brief if missing. Needs DEMO_PASSWORD for new users."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "")
        if len(password) < 10:
            raise CommandError("Set DEMO_PASSWORD (at least 10 characters) to create the demo users.")

        seed_rbac()
        created = []
        for org_file in sorted((ROOT / "config" / "orgs").glob("*.yaml")):
            _, new = onboard_org(org_file, password)
            created += list(new)

        beta_file = ROOT / "sample_data" / "beta_project_b_v1.txt"
        project = Project.objects.filter(org__slug="beta", code="B").first()
        if beta_file.exists() and project and not DocumentVersion.objects.filter(project=project).exists():
            user = get_user_model().objects.filter(email="reviewer@beta.test").first()
            create_version(project=project, user=user,
                           uploaded_file=SimpleUploadedFile("beta_project_b_v1.txt", beta_file.read_bytes()))

        self.stdout.write(self.style.SUCCESS(f"Bootstrap complete. New users: {', '.join(created) or 'none'}"))
