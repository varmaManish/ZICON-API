import json
import uuid

import redis
from django.conf import settings
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from core.tiers import limits_for

TICKET_TTL = 30


def set_refresh_cookie(response, refresh_token: str):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh_token,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        path="/api/v1/auth/",
    )


def clear_refresh_cookie(response):
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path="/api/v1/auth/")


def blacklist_all_tokens(user):
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def issue_ws_ticket(user) -> str:
    """Write ws_ticket:<uuid> (TTL 30 s) per docs/00-contract.md."""
    limits = limits_for(user.tier)
    ticket = str(uuid.uuid4())
    payload = {
        "user_id": str(user.id),
        "tier": user.tier,
        "tier_expires_at": user.tier_expires_at.isoformat() if user.tier_expires_at else None,
        "limits": {
            "max_streams": limits["max_streams"],
            "max_quote_streams": limits["max_quote_streams"],
            "timeframes": limits["timeframes"],
        },
    }
    client = redis.Redis.from_url(settings.REDIS_URL)
    client.set(f"ws_ticket:{ticket}", json.dumps(payload), ex=TICKET_TTL)
    return ticket
