from django.db import models


class Symbol(models.Model):
    class Exchange(models.TextChoices):
        BINANCE = "BINANCE"
        NSE = "NSE"
        BSE = "BSE"

    ticker = models.CharField(max_length=32, unique=True)
    base_asset = models.CharField(max_length=16)
    quote_asset = models.CharField(max_length=16)
    exchange = models.CharField(max_length=8, choices=Exchange.choices, default=Exchange.BINANCE)
    tick_size = models.DecimalField(max_digits=20, decimal_places=8)
    price_precision = models.SmallIntegerField(default=2)
    min_qty = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    delisted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "symbol"

    def __str__(self):
        return self.ticker


class Candle(models.Model):
    class Timeframe(models.TextChoices):
        M1 = "1m"
        M3 = "3m"
        M5 = "5m"
        M15 = "15m"
        M30 = "30m"
        H1 = "1h"
        H2 = "2h"
        H4 = "4h"

    pk = models.CompositePrimaryKey("symbol", "timeframe", "open_time")
    symbol = models.ForeignKey(Symbol, on_delete=models.CASCADE, related_name="candles")
    timeframe = models.CharField(max_length=3, choices=Timeframe.choices)
    open_time = models.DateTimeField()
    open = models.DecimalField(max_digits=20, decimal_places=8)
    high = models.DecimalField(max_digits=20, decimal_places=8)
    low = models.DecimalField(max_digits=20, decimal_places=8)
    close = models.DecimalField(max_digits=20, decimal_places=8)
    volume = models.DecimalField(max_digits=24, decimal_places=8)

    class Meta:
        db_table = "candle"
        indexes = [models.Index(fields=["timeframe", "open_time"], name="candle_tf_time_idx")]
