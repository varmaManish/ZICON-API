from django.contrib import admin
from apps.market.models import Symbol


@admin.register(Symbol)
class SymbolAdmin(admin.ModelAdmin):
    list_display = ("ticker", "exchange", "base_asset", "quote_asset", "price_precision", "is_active", "delisted_at")
    list_filter = ("exchange", "is_active")
    search_fields = ("ticker", "base_asset", "quote_asset")