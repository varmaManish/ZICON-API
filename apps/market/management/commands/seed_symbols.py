import json
from decimal import Decimal
import redis
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.market.models import Symbol

INITIAL_SYMBOLS = [
    {
        "ticker": "BTCUSDT",
        "base_asset": "BTC",
        "quote_asset": "USDT",
        "exchange": Symbol.Exchange.BINANCE,
        "tick_size": Decimal("0.01"),
        "price_precision": 2,
        "min_qty": Decimal("0.00001"),
    },
    {
        "ticker": "ETHUSDT",
        "base_asset": "ETH",
        "quote_asset": "USDT",
        "exchange": Symbol.Exchange.BINANCE,
        "tick_size": Decimal("0.01"),
        "price_precision": 2,
        "min_qty": Decimal("0.0001"),
    },
    {
        "ticker": "SOLUSDT",
        "base_asset": "SOL",
        "quote_asset": "USDT",
        "exchange": Symbol.Exchange.BINANCE,
        "tick_size": Decimal("0.01"),
        "price_precision": 2,
        "min_qty": Decimal("0.001"),
    },
]


class Command(BaseCommand):
    help = "Seed initial Binance symbols into PostgreSQL and sync symbols:active in Redis."

    def handle(self, *args, **options):
        now = timezone.now()
        r = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)

        for item in INITIAL_SYMBOLS:
            symbol, _ = Symbol.objects.update_or_create(
                ticker=item["ticker"],
                defaults={
                    **item,
                    "is_active": True,
                    "activated_at": now,
                    "delisted_at": None,
                },
            )
            r.hset(
                "symbols:active",
                symbol.ticker,
                json.dumps(
                    {
                        "is_active": symbol.is_active,
                        "delisted": symbol.delisted_at is not None,
                    }
                ),
            )
            self.stdout.write(f"Synced {symbol.ticker} -> Postgres + Redis symbols:active")

        self.stdout.write(self.style.SUCCESS("Symbol seeding complete."))