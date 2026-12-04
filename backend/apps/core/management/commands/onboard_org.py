from django.core.management.base import BaseCommand

from apps.core.onboarding import onboard_org
from apps.rbac.seed import seed_rbac


class Command(BaseCommand):
    help = "Onboard (or update) an organisation from a YAML file. No code changes or redeploy needed."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--password", default=None,
                            help="Password for newly created users (default: random, printed once).")

    def handle(self, *args, **opts):
        seed_rbac()
        org, creds = onboard_org(opts["file"], opts["password"])
        self.stdout.write(self.style.SUCCESS(f"Organisation '{org.slug}' is ready."))
        for email, password in creds.items():
            self.stdout.write(f"  new user {email}  password: {password}")
