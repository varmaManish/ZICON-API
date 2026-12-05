import uuid
from django.conf import settings
from django.db import models


class Watchlist(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="watchlists"
    )
    name = models.CharField(max_length=64)

    class Meta:
        db_table = "workspace_watchlist"
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="uq_watchlist_user_name"),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} - {self.name}"


class WatchlistItem(models.Model):
    watchlist = models.ForeignKey(Watchlist, on_delete=models.CASCADE, related_name="items")
    symbol = models.ForeignKey(
        "market.Symbol", on_delete=models.CASCADE, related_name="watchlist_items"
    )
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = "workspace_watchlist_item"
        ordering = ["sort_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["watchlist", "symbol"], name="uq_watchlist_item_symbol"
            ),
        ]


class ChartLayout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="layouts"
    )
    name = models.CharField(max_length=64)
    active_symbol = models.ForeignKey(
        "market.Symbol", on_delete=models.PROTECT, related_name="active_layouts"
    )
    timeframe = models.CharField(max_length=8, default="1m")
    indicators = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "workspace_chart_layout"

    def __str__(self) -> str:
        return f"{self.user.email} - {self.name}"


class ChartDrawing(models.Model):
    class ToolType(models.TextChoices):
        HORIZONTAL_LINE = "HORIZONTAL_LINE", "Horizontal Line"
        TREND_LINE = "TREND_LINE", "Trend Line"
        FIB_RETRACEMENT = "FIB_RETRACEMENT", "Fibonacci Retracement"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    layout = models.ForeignKey(ChartLayout, on_delete=models.CASCADE, related_name="drawings")
    symbol = models.ForeignKey(
        "market.Symbol", on_delete=models.CASCADE, related_name="drawings"
    )
    tool_type = models.CharField(max_length=32, choices=ToolType.choices)
    coordinates = models.JSONField()
    style = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "workspace_chart_drawing"