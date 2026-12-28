"""Create or update the admin account from env/args (idempotent).

  python manage.py ensure_admin --email you@example.com --password '...'
or set ADMIN_EMAIL / ADMIN_PASSWORD in .env and run with no args.
"""
import os

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from users.models import User


class Command(BaseCommand):
    help = "Create/update an ADMIN user (verified, staff, superuser)."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL"))
        parser.add_argument("--password", default=os.getenv("ADMIN_PASSWORD"))

    def handle(self, *args, **opts):
        email, password = opts["email"], opts["password"]
        if not email or not password:
            raise CommandError("Provide --email/--password or ADMIN_EMAIL/ADMIN_PASSWORD.")
        user, created = User.objects.get_or_create(email=email.lower(), defaults={"username": email.lower()})
        user.role, user.is_staff, user.is_superuser, user.is_active = "ADMIN", True, True, True
        user.deleted_at = None
        user.email_verified_at = user.email_verified_at or timezone.now()
        user.set_password(password)
        user.save()
        self.stdout.write(f"{'Created' if created else 'Updated'} admin {user.email}")
