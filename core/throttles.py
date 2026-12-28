from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle


class TierRateThrottle(SimpleRateThrottle):
    """Per-user rate limit chosen by tier (60/min FREE, 300/min PRO)."""

    def get_rate(self):
        return None  # resolved per request in allow_request

    def allow_request(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return True
        self.scope = "tier_pro" if user.tier == "PRO" else "tier_free"
        self.rate = self.THROTTLE_RATES[self.scope]
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.user.pk}


class AuthRateThrottle(ScopedRateThrottle):
    scope = "auth"
