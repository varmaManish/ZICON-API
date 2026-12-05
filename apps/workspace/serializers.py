from rest_framework import serializers
from apps.accounts.models import UserPreference
from apps.market.models import Symbol
from apps.market.services import get_allowed_timeframes
from apps.workspace.models import ChartDrawing, ChartLayout, Watchlist, WatchlistItem
from apps.workspace.quotas import TierLimitExceeded, get_user_quotas


def _resolve_active_symbol(ticker: str) -> Symbol:
    symbol = Symbol.objects.filter(
        ticker=ticker.strip().upper(), is_active=True, delisted_at__isnull=True
    ).first()
    if not symbol:
        raise serializers.ValidationError(f"Active symbol '{ticker}' not found.")
    return symbol


class UserPreferenceSerializer(serializers.ModelSerializer):
    default_layout_id = serializers.UUIDField(
        source="default_layout.id", read_only=True, allow_null=True
    )
    default_layout = serializers.PrimaryKeyRelatedField(
        queryset=ChartLayout.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = UserPreference
        fields = [
            "theme",
            "timezone",
            "price_format",
            "default_chart_type",
            "default_layout",
            "default_layout_id",
        ]

    def validate_default_layout(self, layout: ChartLayout | None) -> ChartLayout | None:
        if layout is None:
            return None
        request = self.context.get("request")
        if request and layout.user_id != request.user.id:
            raise serializers.ValidationError("Layout does not belong to the authenticated user.")
        return layout


class WatchlistItemSerializer(serializers.ModelSerializer):
    symbol = serializers.CharField(source="symbol.ticker", read_only=True)
    exchange = serializers.CharField(source="symbol.exchange", read_only=True)

    class Meta:
        model = WatchlistItem
        fields = ["id", "symbol", "exchange", "sort_order"]


class WatchlistItemCreateSerializer(serializers.Serializer):
    symbol = serializers.CharField()
    sort_order = serializers.IntegerField(required=False, default=0)

    def validate_symbol(self, value: str) -> Symbol:
        return _resolve_active_symbol(value)


class WatchlistSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    items = WatchlistItemSerializer(many=True, read_only=True)

    class Meta:
        model = Watchlist
        fields = ["id", "name", "items"]


class ChartLayoutSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    active_symbol = serializers.CharField()

    class Meta:
        model = ChartLayout
        fields = [
            "id",
            "name",
            "active_symbol",
            "timeframe",
            "indicators",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]

    def validate_active_symbol(self, value: str) -> Symbol:
        return _resolve_active_symbol(value)

    def validate_timeframe(self, value: str) -> str:
        tf = value.strip()
        allowed = get_allowed_timeframes()
        if tf not in allowed:
            raise serializers.ValidationError(
                f"Unsupported timeframe '{tf}'. Allowed: {sorted(allowed)}"
            )
        return tf

    def validate_indicators(self, value) -> list:
        if not isinstance(value, list):
            raise serializers.ValidationError("'indicators' must be a JSON list.")
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            tier, quotas = get_user_quotas(request.user)
            max_ind = quotas["max_indicators_per_layout"]
            if len(value) > max_ind:
                raise TierLimitExceeded(
                    f"{tier} tier allows up to {max_ind} indicators per chart layout.",
                    tier=tier,
                )
        return value

    def to_representation(self, instance: ChartLayout) -> dict:
        data = super().to_representation(instance)
        data["active_symbol"] = instance.active_symbol.ticker
        return data


class ChartDrawingSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    symbol = serializers.CharField()

    class Meta:
        model = ChartDrawing
        fields = ["id", "symbol", "tool_type", "coordinates", "style"]
        read_only_fields = ["id"]

    def validate_symbol(self, value: str) -> Symbol:
        return _resolve_active_symbol(value)

    def validate_tool_type(self, value: str) -> str:
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            tier, quotas = get_user_quotas(request.user)
            if value not in quotas["allowed_tools"]:
                raise TierLimitExceeded(
                    f"Drawing tool '{value}' requires a PRO subscription.",
                    tier=tier,
                )
        return value

    def validate_coordinates(self, value):
        if not isinstance(value, (dict, list)) or not value:
            raise serializers.ValidationError("'coordinates' must be a non-empty JSON object or list.")
        return value

    def to_representation(self, instance: ChartDrawing) -> dict:
        data = super().to_representation(instance)
        data["symbol"] = instance.symbol.ticker
        return data