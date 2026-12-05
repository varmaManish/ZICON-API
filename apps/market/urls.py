from django.urls import path
from apps.market.views import CandleHistoryView, SymbolListView, SymbolQuoteListView

urlpatterns = [
    path("symbols/", SymbolListView.as_view(), name="market-symbol-list"),
    path("symbols/quotes/", SymbolQuoteListView.as_view(), name="market-symbol-quotes"),
    path("candles/", CandleHistoryView.as_view(), name="market-candle-history"),
]