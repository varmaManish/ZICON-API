from django.db.models import Q
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.market.models import Symbol
from apps.market.serializers import SymbolSerializer
from apps.market.services import (
    fetch_candles,
    fetch_latest_quotes,
    get_allowed_timeframes,
)


class SymbolListView(APIView):
    def get(self, request: Request) -> Response:
        qs = Symbol.objects.filter(is_active=True, delisted_at__isnull=True).order_by("ticker")

        exchange = request.query_params.get("exchange")
        if exchange:
            qs = qs.filter(exchange=exchange.upper())

        query = request.query_params.get("q")
        if query:
            qs = qs.filter(
                Q(ticker__icontains=query)
                | Q(base_asset__icontains=query)
                | Q(quote_asset__icontains=query)
            )

        serializer = SymbolSerializer(qs, many=True)
        return Response({"count": len(serializer.data), "results": serializer.data})


class SymbolQuoteListView(APIView):
    def get(self, request: Request) -> Response:
        raw_symbols = request.query_params.get("symbols")
        tickers = None
        if raw_symbols:
            tickers = [s.strip().upper() for s in raw_symbols.split(",") if s.strip()]

        quotes = fetch_latest_quotes(tickers)
        return Response({"count": len(quotes), "results": quotes})


class CandleHistoryView(APIView):
    def get(self, request: Request) -> Response:
        ticker = (request.query_params.get("symbol") or "").strip().upper()
        if not ticker:
            return Response(
                {"detail": "Query parameter 'symbol' is required (e.g. ?symbol=BTCUSDT)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        timeframe = (request.query_params.get("timeframe") or "1m").strip()
        allowed_timeframes = get_allowed_timeframes()
        if timeframe not in allowed_timeframes:
            return Response(
                {
                    "detail": f"Unsupported timeframe '{timeframe}'. Allowed: {sorted(allowed_timeframes)}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            from_param = request.query_params.get("from")
            to_param = request.query_params.get("to")
            limit_param = request.query_params.get("limit")

            from_ms = int(from_param) if from_param is not None else None
            to_ms = int(to_param) if to_param is not None else None
            limit = int(limit_param) if limit_param is not None else 500
        except ValueError:
            return Response(
                {"detail": "'from', 'to', and 'limit' must be valid integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if limit < 1 or limit > 1500:
            return Response(
                {"detail": "'limit' must be between 1 and 1500."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        symbol = Symbol.objects.filter(ticker=ticker, is_active=True).first()
        if not symbol:
            return Response(
                {"detail": f"Active symbol '{ticker}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        candles = fetch_candles(
            symbol=symbol,
            timeframe=timeframe,
            from_ms=from_ms,
            to_ms=to_ms,
            limit=limit,
        )
        return Response(
            {
                "symbol": symbol.ticker,
                "exchange": symbol.exchange,
                "timeframe": timeframe,
                "count": len(candles),
                "candles": candles,
            }
        )