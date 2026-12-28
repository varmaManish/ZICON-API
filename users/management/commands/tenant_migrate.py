"""Create / update every user's tenant schema (the analogue of OctaNet's `multi_db_migrate`).

  python manage.py migrate          # shared schema (users, symbols, candles, ...)
  python manage.py tenant_migrate   # each user's schema (watchlists, layouts, drawings, preferences)

Run both after changing a tenant model. One broken tenant never stops the others.
"""
from django.core.management.base import BaseCommand

from core.tenancy import provision_tenant
from users.models import User


class Command(BaseCommand):
    help = "Provision and migrate the per-user schema of every account."

    def handle(self, *args, **opts):
        ok, failed = 0, []
        users = list(User.objects.order_by("date_joined").values_list("pk", "email"))
        for pk, email in users:
            try:
                provision_tenant(pk)
                ok += 1
            except Exception as e:  # noqa: BLE001 - report and continue
                failed.append((email, f"{type(e).__name__}: {e}"))
        self.stdout.write(self.style.SUCCESS(f"{ok}/{len(users)} tenant schemas up to date"))
        for email, err in failed:
            self.stderr.write(f"FAILED {email}: {err}")
