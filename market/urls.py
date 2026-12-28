from django.urls import path

from market import views

urlpatterns = [
    path("symbols/", views.SymbolListView.as_view(), name="symbols"),
    path("symbols/quotes/", views.QuotesView.as_view(), name="symbol-quotes"),
    path("candles/", views.CandleView.as_view(), name="candles"),
]
