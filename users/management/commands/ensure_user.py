"""Create or update an ordinary (TRADER) account: verified email, FREE plan, own tenant schema.

  python manage.py ensure_user --email demo@zicon.local --password 'Demo-user-2026!'
Add --pro to give the account the PRO plan. Safe to run repeatedly.
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from users.models import User


class Command(BaseCommand):
    help = "Create/update a verified TRADER user (its tenant schema is created automatically)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--pro", action="store_true")

    def handle(self, *args, **opts):
        email = opts["email"].strip().lower()
        if len(opts["password"]) < 8:
            raise CommandError("Password must be at least 8 characters.")
        user, created = User.objects.get_or_create(email=email, defaults={"username": email})
        user.role = User.Role.TRADER
        user.is_active = True
        user.deleted_at = None
        user.email_verified_at = user.email_verified_at or timezone.now()
        user.tier = User.Tier.PRO if opts["pro"] else User.Tier.FREE
        user.set_password(opts["password"])
        user.save()
        self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} user {user.email} ({user.tier})"))
