from rest_framework import serializers
from apps.market.models import Symbol


class SymbolSerializer(serializers.ModelSerializer):
    tick_size = serializers.CharField()
    min_qty = serializers.CharField()

    class Meta:
        model = Symbol
        fields = [
            "ticker",
            "base_asset",
            "quote_asset",
            "exchange",
            "tick_size",
            "price_precision",
            "min_qty",
            "is_active",
        ]