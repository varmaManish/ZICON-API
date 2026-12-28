from rest_framework import permissions

from core.tiers import limits_for


class IsAuthenticatedUser(permissions.IsAuthenticated):
    message = "You do not have access to this resource."


class IsAdminRole(permissions.BasePermission):
    message = "Admin access required."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == "ADMIN")


class IsEmailVerified(permissions.BasePermission):
    code = "EMAIL_NOT_VERIFIED"
    message = "Email address is not verified."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.email_verified_at)


class TierLimitPermission(permissions.BasePermission):
    """Views set `tier_limit_key`; checked against current count via `get_limit_count`."""

    message = "Tier limit reached."

    def has_permission(self, request, view):
        key = getattr(view, "tier_limit_key", None)
        if not key or request.method != "POST":
            return True
        limit = limits_for(request.user.tier).get(key)
        return limit is None or view.get_limit_count(request) < limit
