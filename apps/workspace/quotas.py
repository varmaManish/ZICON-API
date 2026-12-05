from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException


class TierLimitExceeded(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "tier_limit_exceeded"

    def __init__(self, detail: str, tier: str) -> None:
        super().__init__(
            {
                "detail": detail,
                "code": "TIER_LIMIT_EXCEEDED",
                "tier": tier,
                "upgrade_required": True,
            }
        )


TIER_QUOTAS: dict[str, dict] = {
    "FREE": {
        "max_watchlists": 1,
        "max_items_per_watchlist": 5,
        "max_layouts": 1,
        "max_indicators_per_layout": 2,
        "max_drawings_per_layout": 5,
        "allowed_tools": {"HORIZONTAL_LINE", "TREND_LINE"},
    },
    "PRO": {
        "max_watchlists": 20,
        "max_items_per_watchlist": 100,
        "max_layouts": 25,
        "max_indicators_per_layout": 20,
        "max_drawings_per_layout": 200,
        "allowed_tools": {"HORIZONTAL_LINE", "TREND_LINE", "FIB_RETRACEMENT"},
    },
}


def get_effective_tier(user) -> str:
    if getattr(user, "is_superuser", False) or getattr(user, "role", "") == "ADMIN":
        return "PRO"
    tier = getattr(user, "tier", "FREE")
    expires_at = getattr(user, "tier_expires_at", None)
    if tier == "PRO" and expires_at is not None and expires_at <= timezone.now():
        return "FREE"
    return tier if tier in TIER_QUOTAS else "FREE"


def get_user_quotas(user) -> tuple[str, dict]:
    tier = get_effective_tier(user)
    return tier, TIER_QUOTAS[tier]