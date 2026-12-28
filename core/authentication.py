from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken


class CustomJWTAuthentication(JWTAuthentication):
    """JWT auth that also rejects soft-deleted or inactive accounts."""

    def authenticate(self, request):
        try:
            result = super().authenticate(request)
        except InvalidToken:
            raise AuthenticationFailed("Authentication failed. Token is invalid or expired.")
        if result is None:
            return None
        user, token = result
        if user.deleted_at is not None or not user.is_active:
            raise AuthenticationFailed("Account is inactive.")
        return user, token
