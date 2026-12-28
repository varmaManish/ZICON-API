from django.contrib import admin

from market.models import Symbol


@admin.register(Symbol)
class SymbolAdmin(admin.ModelAdmin):
    list_display = ("ticker", "exchange", "is_active", "delisted_at")
    list_filter = ("exchange", "is_active")
    search_fields = ("ticker", "base_asset", "quote_asset")
    # Candle is intentionally not registered: Django admin does not support composite PKs.
