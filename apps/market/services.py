import json
from datetime import datetime, timezone as dt_timezone
from functools import lru_cache
from pathlib import Path
from django.conf import settings
from apps.market.models import Candle, Symbol
from apps.market.redis_client import get_redis_client


@lru_cache(maxsize=1)
def get_retention_contract() -> dict:
    contract_path = Path(settings.BASE_DIR) / "contracts" / "retention.json"
    with contract_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_allowed_timeframes() -> set[str]:
    contract = get_retention_contract()
    return {"1s", *contract.get("stored_timeframes", ["1m", "5m", "15m", "1h"])}


def _format_db_candle(candle: Candle, symbol: Symbol) -> dict:
    open_time_ms = (
        int(candle.open_time.timestamp() * 1000)
        if isinstance(candle.open_time, datetime)
        else int(candle.open_time)
    )
    return {
        "symbol": symbol.ticker,
        "exchange": symbol.exchange,
        "timeframe": candle.timeframe,
        "open_time": open_time_ms,
        "open": str(candle.open),
        "high": str(candle.high),
        "low": str(candle.low),
        "close": str(candle.close),
        "volume": str(candle.volume),
        "is_closed": getattr(candle, "is_closed", True),
    }

def fetch_candles(
    symbol: Symbol,
    timeframe: str,
    from_ms: int | None = None,
    to_ms: int | None = None,
    limit: int = 500,
) -> list[dict]:
    r = get_redis_client()

    # 1s bars live only in the Memurai sorted-set ring buffer
    if timeframe == "1s":
        ring_key = f"candles:1s:{symbol.ticker}"
        if from_ms is not None or to_ms is not None:
            min_score = from_ms if from_ms is not None else "-inf"
            max_score = to_ms if to_ms is not None else "+inf"
            raw_items = r.zrangebyscore(ring_key, min_score, max_score)
            bars = [json.loads(item) for item in raw_items]
            return bars[-limit:]
        raw_items = r.zrange(ring_key, -limit, -1)
        return [json.loads(item) for item in raw_items]

    # Stored timeframes: query PostgreSQL history first (latest `limit` bars)
    qs = Candle.objects.filter(symbol=symbol, timeframe=timeframe)
    if from_ms is not None:
        qs = qs.filter(open_time__gte=datetime.fromtimestamp(from_ms / 1000, tz=dt_timezone.utc))
    if to_ms is not None:
        qs = qs.filter(open_time__lte=datetime.fromtimestamp(to_ms / 1000, tz=dt_timezone.utc))

    db_rows = list(qs.order_by("-open_time")[:limit])
    db_rows.reverse()

    bars_by_open_time: dict[int, dict] = {}
    for row in db_rows:
        formatted = _format_db_candle(row, symbol)
        bars_by_open_time[formatted["open_time"]] = formatted

    # Merge any recent closed bars buffered in Memurai during rollover
    recent_key = f"candles:recent:{symbol.ticker}:{timeframe}"
    for raw in r.zrange(recent_key, -10, -1):
        bar = json.loads(raw)
        ot = bar["open_time"]
        if (from_ms is None or ot >= from_ms) and (to_ms is None or ot <= to_ms):
            bars_by_open_time[ot] = bar

    # Overlay the active, unclosed candle from Memurai (Redis wins on open_time collision)
    live_raw = r.get(f"candles:live:{symbol.ticker}:{timeframe}")
    if live_raw:
        live_bar = json.loads(live_raw)
        ot = live_bar["open_time"]
        if (from_ms is None or ot >= from_ms) and (to_ms is None or ot <= to_ms):
            bars_by_open_time[ot] = live_bar

    merged = [bars_by_open_time[k] for k in sorted(bars_by_open_time.keys())]
    return merged[-limit:]


def fetch_latest_quotes(tickers: list[str] | None = None) -> list[dict]:
    qs = Symbol.objects.filter(is_active=True, delisted_at__isnull=True).order_by("ticker")
    if tickers:
        qs = qs.filter(ticker__in=tickers)

    symbols = list(qs)
    if not symbols:
        return []

    r = get_redis_client()
    ticker_list = [s.ticker for s in symbols]
    cached_quotes = r.hmget("quotes:latest", ticker_list)

    results: list[dict] = []
    for symbol, raw_quote in zip(symbols, cached_quotes):
        if raw_quote:
            results.append(json.loads(raw_quote))
            continue

        # Fallback to latest PostgreSQL 1m candle when live feed has not published yet
        latest_bar = (
            Candle.objects.filter(symbol=symbol, timeframe="1m")
            .order_by("-open_time")
            .first()
        )
        results.append(
            {
                "symbol": symbol.ticker,
                "exchange": symbol.exchange,
                "price": str(latest_bar.close) if latest_bar else "0",
                "open_time": latest_bar.open_time if latest_bar else None,
                "volume": str(latest_bar.volume) if latest_bar else "0",
                "source": "postgres_fallback" if latest_bar else "uninitialized",
            }
        )

    return results