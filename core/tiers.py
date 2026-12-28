"""Single source of truth for tier limits (docs/02-schema.md tier matrix)."""

FREE, PRO = "FREE", "PRO"

TIER_LIMITS = {
    FREE: {
        "watchlists": 1, "symbols_per_watchlist": 10, "layouts": 1,
        "indicators_per_chart": 2, "timeframes": ["1m", "3m", "5m", "15m", "30m", "1h"],
        "drawings_per_symbol": 5, "max_streams": 3, "max_quote_streams": 10,
        "ws_connections": 3, "rest_rate": "60/min",
    },
    PRO: {
        "watchlists": 10, "symbols_per_watchlist": 100, "layouts": None,
        "indicators_per_chart": None,
        "timeframes": ["1s", "1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h"],
        "drawings_per_symbol": None, "max_streams": 25, "max_quote_streams": 100,
        "ws_connections": 3, "rest_rate": "300/min",
    },
}


def limits_for(tier: str) -> dict:
    return TIER_LIMITS.get(tier, TIER_LIMITS[FREE])
