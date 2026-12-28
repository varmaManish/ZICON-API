import re

from rest_framework import serializers

from market.models import Symbol


class SymbolSerializer(serializers.ModelSerializer):
    class Meta:
        model = Symbol
        fields = (
            "id", "ticker", "base_asset", "quote_asset", "exchange", "tick_size",
            "price_precision", "min_qty", "is_active", "delisted_at",
        )
        read_only_fields = ("delisted_at",)  # delisting goes through PATCH /admin/symbols/<id>/ {delisted: true}

    def validate_ticker(self, value):
        value = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{2,20}", value):
            raise serializers.ValidationError("Use 2-20 letters/digits, e.g. BTCUSDT.")
        return value

    def validate_tick_size(self, value):
        if value <= 0:
            raise serializers.ValidationError("Must be greater than 0.")
        return value

    def validate_price_precision(self, value):
        if not 0 <= value <= 12:
            raise serializers.ValidationError("Use a number from 0 to 12.")
        return value
