from datetime import timedelta

from celery import shared_task
from django.db import connection
from django.utils import timezone

from market import retention

PURGE_SQL = """
DELETE FROM candle WHERE (symbol_id, timeframe, open_time) IN (
  SELECT symbol_id, timeframe, open_time FROM candle
  WHERE timeframe = %s AND open_time < %s LIMIT %s
)
"""


def purge(now=None) -> int:
    """Hard-delete candles older than retention in batches; returns rows deleted."""
    cfg = retention.load()
    cutoff = (now or timezone.now()) - timedelta(hours=cfg["retention_hours"])
    batch = cfg["purge_batch_size"]
    total = 0
    for tf in cfg["stored_timeframes"]:
        while True:
            with connection.cursor() as cur:
                cur.execute(PURGE_SQL, [tf, cutoff, batch])
                n = cur.rowcount
            total += n
            if n < batch:
                break
    return total


def trim_redis(now=None) -> int:
    """Delete Redis keys the live pipeline will never touch again; returns keys removed.

    * `candle:live:<sym>:<tf>` / `candle:1s:<sym>` of symbols that are no longer active (deactivated,
      delisted) are never overwritten, so they would live forever.
    * A live bar older than the retention window is stale for active symbols too (ingestor was down).
    Keys that already expire on their own (candle:closed, quote, heartbeat) are left alone.
    """
    import logging

    import redis
    from django.conf import settings

    from market.models import Symbol

    cfg = retention.load()
    window = cfg["retention_hours"] * 3600
    now_ts = (now or timezone.now()).timestamp()
    active = set(Symbol.objects.filter(is_active=True, delisted_at__isnull=True).values_list("ticker", flat=True))
    removed = 0
    try:
        r = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
        for key in r.scan_iter(match="candle:live:*", count=500):
            _, _, sym, _tf = key.split(":", 3)
            open_time = r.hget(key, "open_time")
            stale = sym not in active or (open_time is not None and now_ts - int(open_time) > window)
            if stale:
                removed += r.delete(key)
        for key in r.scan_iter(match="candle:1s:*", count=500):
            if key.split(":", 2)[2] not in active:
                removed += r.delete(key)
    except Exception:  # noqa: BLE001 - Redis trouble must never block the database purge
        logging.getLogger("market.purge").exception("redis trim failed")
    return removed


@shared_task
def purge_expired_candles():
    return {"rows": purge(), "redis_keys": trim_redis()}
