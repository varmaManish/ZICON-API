import json

import redis
from django.conf import settings

from admin_audit.models import AuditLog


def audit(request, action, target_type="", target_id="", payload=None):
    return AuditLog.objects.create(
        actor=request.user, action=action, target_type=target_type,
        target_id=str(target_id), payload=payload or {},
        ip=request.META.get("REMOTE_ADDR"),
    )


def redis_client():
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


def sync_symbol_active(symbol):
    """Mirror symbol state into Redis `symbols:active` for ingestor and gateway."""
    r = redis_client()
    r.hset("symbols:active", symbol.ticker, json.dumps(
        {"is_active": symbol.is_active, "delisted": symbol.delisted_at is not None}
    ))


def publish(channel: str, message: dict):
    redis_client().publish(channel, json.dumps(message))
