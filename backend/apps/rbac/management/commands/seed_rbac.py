from django.core.management.base import BaseCommand

from apps.rbac.seed import seed_rbac


class Command(BaseCommand):
    help = "Create/refresh permissions and system roles (idempotent)."

    def handle(self, *args, **options):
        n_perms, n_roles = seed_rbac()
        self.stdout.write(self.style.SUCCESS(f"Seeded {n_perms} permissions and {n_roles} system roles."))
