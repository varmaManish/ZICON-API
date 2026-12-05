from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.market.models import Candle
from apps.market.services import get_retention_contract


class Command(BaseCommand):
    help = "Hard-delete market_candle rows older than retention_hours defined in contracts/retention.json."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report how many rows would be deleted without modifying PostgreSQL.",
        )

    def handle(self, *args, **options):
        contract = get_retention_contract()
        retention_hours = int(contract.get("retention_hours", 5))
        cutoff = timezone.now() - timedelta(hours=retention_hours)

        expired_qs = Candle.objects.filter(open_time__lt=cutoff)
        count = expired_qs.count()

        if options["dry_run"]:
            self.stdout.write(
                f"[DRY RUN] Found {count} candle rows older than {retention_hours}h (cutoff: {cutoff.isoformat()})."
            )
            return

        deleted_count, _ = expired_qs.delete()
        self.stdout.write(
            self.style.SUCCESS(
                f"Purged {deleted_count} expired candle rows older than {retention_hours}h (cutoff: {cutoff.isoformat()})."
            )
        )