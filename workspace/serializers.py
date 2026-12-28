import math

from rest_framework import serializers

from core.tiers import limits_for
from market.models import Symbol
from workspace.models import ChartDrawing, ChartLayout, Watchlist, WatchlistItem

TOOL_POINTS = {"HORIZONTAL_LINE": 1, "TREND_LINE": 2, "FIB_RETRACEMENT": 2}
INDICATOR_TYPES = {"SMA", "EMA", "RSI"}
MAX_JSON_BYTES = 8_000


class WatchlistItemSerializer(serializers.ModelSerializer):
    ticker = serializers.CharField(source="symbol.ticker", read_only=True)

    class Meta:
        model = WatchlistItem
        fields = ("ticker", "sort_order")


class WatchlistSerializer(serializers.ModelSerializer):
    items = WatchlistItemSerializer(many=True, read_only=True)

    class Meta:
        model = Watchlist
        fields = ("id", "name", "items")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        qs = Watchlist.objects.filter(user=self.context["request"].user, name=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("You already have a watchlist with this name.")
        return value


def validate_indicators(value, tier):
    if not isinstance(value, list):
        raise serializers.ValidationError("indicators must be a list.")
    cap = limits_for(tier)["indicators_per_chart"]
    if cap is not None and len(value) > cap:
        raise serializers.ValidationError(f"{tier} plan allows at most {cap} indicators per chart.")
    for ind in value:
        if (not isinstance(ind, dict) or ind.get("type") not in INDICATOR_TYPES
                or not isinstance(ind.get("period"), int) or isinstance(ind.get("period"), bool)
                or not 1 <= ind["period"] <= 500):
            raise serializers.ValidationError(
                "Each indicator needs type SMA/EMA/RSI and an integer period 1-500.")
    return value


class ChartLayoutSerializer(serializers.ModelSerializer):
    active_symbol = serializers.SlugRelatedField(
        slug_field="ticker", queryset=Symbol.objects.all(), allow_null=True, required=False)

    class Meta:
        model = ChartLayout
        fields = ("id", "name", "active_symbol", "timeframe", "indicators", "updated_at")
        read_only_fields = ("id", "updated_at")

    def validate_timeframe(self, value):
        tier = self.context["request"].user.tier
        if value not in limits_for(tier)["timeframes"]:
            raise serializers.ValidationError("Timeframe not available on your plan.")
        return value

    def validate_indicators(self, value):
        return validate_indicators(value, self.context["request"].user.tier)


class ChartDrawingSerializer(serializers.ModelSerializer):
    symbol = serializers.SlugRelatedField(slug_field="ticker", queryset=Symbol.objects.all())
    # The browser creates drawings optimistically with its own UUID so undo/redo and sync share ids.
    id = serializers.UUIDField(required=False)

    class Meta:
        model = ChartDrawing
        fields = ("id", "symbol", "tool_type", "coordinates", "style")

    def validate_id(self, value):
        if self.instance is not None:
            if value != self.instance.pk:
                raise serializers.ValidationError("id cannot be changed.")
        elif ChartDrawing.objects.filter(pk=value).exists():
            raise serializers.ValidationError("A drawing with this id already exists.")
        return value

    def validate(self, attrs):
        tool = attrs.get("tool_type", getattr(self.instance, "tool_type", None))
        coords = attrs.get("coordinates", getattr(self.instance, "coordinates", None))
        pts = coords
        if (not isinstance(pts, list) or len(pts) != TOOL_POINTS.get(tool, -1)
                or not all(_valid_point(p) for p in pts)):
            raise serializers.ValidationError(
                {"coordinates": f"{tool} needs exactly {TOOL_POINTS.get(tool)} point(s) of {{time, price}}."})
        style = attrs.get("style", {})
        if style and (not isinstance(style, dict) or len(str(style)) > 500):
            raise serializers.ValidationError({"style": "Invalid style."})
        if len(str(coords)) > MAX_JSON_BYTES:
            raise serializers.ValidationError({"coordinates": "Too large."})
        return attrs


def _valid_point(p):
    return (isinstance(p, dict) and set(p) == {"time", "price"}
            and all(isinstance(p[k], (int, float)) and not isinstance(p[k], bool)
                    and math.isfinite(p[k]) for k in p))
