import uuid

from django.conf import settings
from django.db import models

from market.models import Symbol


# Tenant tables live in each user's own schema. Their foreign keys into SHARED tables (user, symbol) use
# DO_NOTHING so Django's delete collector never queries tenant tables from the shared schema (they are not
# there). The database constraint still blocks deleting a user/symbol that tenant rows reference, which is
# why account deletion drops the user's schema first (users/purge.py) and symbols are delisted, not deleted.
class Watchlist(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.DO_NOTHING, related_name="watchlists")
    name = models.CharField(max_length=64)

    class Meta:
        db_table = "watchlist"
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="uniq_watchlist_name")]


class WatchlistItem(models.Model):
    watchlist = models.ForeignKey(Watchlist, on_delete=models.CASCADE, related_name="items")
    symbol = models.ForeignKey(Symbol, on_delete=models.DO_NOTHING)
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = "watchlist_item"
        ordering = ("sort_order", "id")
        constraints = [models.UniqueConstraint(fields=["watchlist", "symbol"], name="uniq_watchlist_symbol")]


class ChartLayout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.DO_NOTHING, related_name="layouts")
    name = models.CharField(max_length=64)
    active_symbol = models.ForeignKey(Symbol, null=True, blank=True, on_delete=models.DO_NOTHING)
    timeframe = models.CharField(max_length=3, default="1m")
    indicators = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)  # also the ETag / optimistic-concurrency token

    class Meta:
        db_table = "chart_layout"


class ChartDrawing(models.Model):
    class Tool(models.TextChoices):
        HORIZONTAL_LINE = "HORIZONTAL_LINE"
        TREND_LINE = "TREND_LINE"
        FIB_RETRACEMENT = "FIB_RETRACEMENT"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    layout = models.ForeignKey(ChartLayout, on_delete=models.CASCADE, related_name="drawings")
    symbol = models.ForeignKey(Symbol, on_delete=models.DO_NOTHING)
    tool_type = models.CharField(max_length=20, choices=Tool.choices)
    coordinates = models.JSONField()
    style = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "chart_drawing"
