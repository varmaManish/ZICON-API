import json
from datetime import datetime, timedelta, timezone as dt_tz

import redis
from django.conf import settings
from django.db.models import Q
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import ForbiddenException, ResourceNotFound, ValidationException
from core.tiers import limits_for
from market import retention
from market.models import Candle, Symbol
from market.serializers import SymbolSerializer

CANDLE_FIELDS = ("open", "high", "low", "close", "volume")


def _redis():
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


class SymbolListView(generics.ListAPIView):
    serializer_class = SymbolSerializer

    def get_queryset(self):
        qs = Symbol.objects.filter(is_active=True).order_by("ticker")
        p = self.request.query_params
        if p.get("exchange"):
            qs = qs.filter(exchange=p["exchange"].upper())
        if p.get("search"):
            s = p["search"]
            qs = qs.filter(
                Q(ticker__icontains=s) | Q(base_asset__icontains=s) | Q(quote_asset__icontains=s)
            )
        return qs


class QuotesView(APIView):
    def get(self, request):
        symbols = [s for s in request.query_params.get("symbols", "").split(",") if s][:100]
        r = _redis()
        return Response({s: r.hgetall(f"quote:{s}") for s in symbols})


def _bar_from_hash(h: dict) -> dict | None:
    if not h or "open_time" not in h:
        return None
    return {"open_time": int(h["open_time"]), **{k: h[k] for k in CANDLE_FIELDS}}


class CandleView(APIView):
    def get(self, request):
        p = request.query_params
        ticker, tf = p.get("symbol", "").upper(), p.get("tf", "")
        if not ticker or not tf:
            raise ValidationException(message="symbol and tf are required.")
        if tf not in limits_for(request.user.tier)["timeframes"]:
            raise ForbiddenException(code="TIMEFRAME_NOT_ALLOWED", message="Timeframe not allowed.")
        symbol = Symbol.objects.filter(ticker=ticker).first()
        if not symbol:
            raise ResourceNotFound(message="Unknown symbol.")
        try:
            limit = min(int(p.get("limit", 300)), 1000)
            before = int(p["before"]) if p.get("before") else None
        except ValueError:
            raise ValidationException(message="limit/before must be integers.")

        r = _redis()
        if tf == "1s":
            raw = r.lrange(f"candle:1s:{ticker}", 0, limit - 1)
            bars = sorted((json.loads(x) for x in raw), key=lambda b: b["open_time"])
            if before:
                bars = [b for b in bars if b["open_time"] < before]
            return Response({"results": bars[-limit:], "has_more": False, "oldest_available": None})

        qs = Candle.objects.filter(symbol=symbol, timeframe=tf)
        if before:
            qs = qs.filter(open_time__lt=datetime.fromtimestamp(before, dt_tz.utc))
        rows = list(qs.order_by("-open_time")[: limit + 1])
        has_more = len(rows) > limit
        merged = {
            int(c.open_time.timestamp()): {
                "open_time": int(c.open_time.timestamp()),
                **{k: str(getattr(c, k)) for k in CANDLE_FIELDS},
            }
            for c in rows[:limit]
        }
        if not before:  # redis bars only extend the newest edge; DB wins, closed > live
            for key in (f"candle:live:{ticker}:{tf}", f"candle:closed:{ticker}:{tf}"):
                bar = _bar_from_hash(r.hgetall(key))
                if bar and (key.startswith("candle:closed") or bar["open_time"] not in merged):
                    merged.setdefault(bar["open_time"], bar)
        results = [merged[k] for k in sorted(merged)]

        edge = datetime.now(dt_tz.utc) - timedelta(hours=retention.retention_hours())
        oldest = results[0]["open_time"] if results else None
        if oldest is not None and oldest <= int(edge.timestamp()):
            has_more = False
        return Response({"results": results, "has_more": has_more, "oldest_available": oldest})
