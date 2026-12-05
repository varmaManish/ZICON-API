from django.db import models


class Symbol(models.Model):
    class Exchange(models.TextChoices):
        BINANCE = "BINANCE", "Binance"
        NSE = "NSE", "NSE"
        BSE = "BSE", "BSE"

    ticker = models.CharField(max_length=32, unique=True)
    base_asset = models.CharField(max_length=16)
    quote_asset = models.CharField(max_length=16)
    exchange = models.CharField(
        max_length=16, choices=Exchange.choices, default=Exchange.BINANCE
    )
    tick_size = models.DecimalField(max_digits=20, decimal_places=8)
    price_precision = models.SmallIntegerField()
    min_qty = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    delisted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "market_symbol"
        ordering = ["ticker"]

    def __str__(self) -> str:
        return f"{self.ticker} ({self.exchange})"


class Candle(models.Model):
    class Timeframe(models.TextChoices):
        M1 = "1m", "1 Minute"
        M5 = "5m", "5 Minutes"
        M15 = "15m", "15 Minutes"
        H1 = "1h", "1 Hour"
        H4 = "4h", "4 Hours"

    pk = models.CompositePrimaryKey("symbol", "timeframe", "open_time")
    symbol = models.ForeignKey(Symbol, on_delete=models.CASCADE, related_name="candles")
    timeframe = models.CharField(max_length=8, choices=Timeframe.choices)
    open_time = models.DateTimeField()
    open = models.DecimalField(max_digits=20, decimal_places=8)
    high = models.DecimalField(max_digits=20, decimal_places=8)
    low = models.DecimalField(max_digits=20, decimal_places=8)
    close = models.DecimalField(max_digits=20, decimal_places=8)
    volume = models.DecimalField(max_digits=24, decimal_places=8)

    class Meta:
        db_table = "market_candle"
        indexes = [
            models.Index(fields=["timeframe", "open_time"], name="idx_candle_tf_open_time"),
        ]

    def __str__(self) -> str:
        return f"{self.symbol.ticker} {self.timeframe} @ {self.open_time.isoformat()}"