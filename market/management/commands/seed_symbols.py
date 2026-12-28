"""Create the default trading symbols (idempotent) and publish them for the ingestor and gateway.

  python manage.py seed_symbols                 # BTCUSDT, ETHUSDT
  python manage.py seed_symbols SOLUSDT BNBUSDT # extra symbols (must exist on Binance spot)
"""
import re

from django.core.management.base import BaseCommand
from django.utils import timezone

from market.models import Symbol

DEFAULTS = ["BTCUSDT", "ETHUSDT"]
QUOTES = ["USDT", "USDC", "BUSD", "FDUSD", "BTC", "ETH", "BNB"]


class Command(BaseCommand):
    help = "Create default symbols and sync them to Redis (symbols:active)."

    def add_arguments(self, parser):
        parser.add_argument("tickers", nargs="*", help="extra tickers, e.g. SOLUSDT")

    def handle(self, *args, **opts):
        tickers = [t.upper() for t in (opts["tickers"] or DEFAULTS)]
        made = 0
        for t in tickers:
            if not re.fullmatch(r"[A-Z0-9]{2,20}", t):
                self.stderr.write(f"skipped invalid ticker {t!r}")
                continue
            quote = next((q for q in QUOTES if t.endswith(q) and len(t) > len(q)), None)
            base = t[: -len(quote)] if quote else t
            sym, created = Symbol.objects.get_or_create(
                ticker=t,
                defaults=dict(base_asset=base, quote_asset=quote or "", tick_size="0.01",
                              price_precision=2, activated_at=timezone.now()),
            )
            made += created
            try:
                from admin_audit.services import sync_symbol_active
                sync_symbol_active(sym)
            except Exception as e:  # noqa: BLE001 - Redis may not be up yet; symbols are in the DB anyway
                self.stderr.write(f"could not sync {t} to Redis ({type(e).__name__}); start Redis and rerun")
        self.stdout.write(self.style.SUCCESS(f"{made} created, {len(tickers) - made} already existed"))
