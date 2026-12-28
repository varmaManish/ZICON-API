from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from auths import utils
from auths.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
)
from core.exceptions import AuthenticationException, ForbiddenException, ValidationException
from core.throttles import AuthRateThrottle
from users.serializers import UserSerializer


class _AuthPublic(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]
    throttle_scope = "auth"


class RegisterView(_AuthPublic):
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(_AuthPublic):
    def post(self, request):
        s = LoginSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        user = s.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        response = Response({"access": str(refresh.access_token), "user": UserSerializer(user).data})
        utils.set_refresh_cookie(response, str(refresh))
        return response


class RefreshView(_AuthPublic):
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            raise AuthenticationException(message="Refresh token missing.")
        try:
            old = RefreshToken(raw)
            user_id = old["user_id"]
            old.blacklist()
        except TokenError:
            raise AuthenticationException(message="Refresh token invalid or expired.")
        from users.models import User

        user = User.objects.filter(id=user_id, deleted_at__isnull=True, is_active=True).first()
        if not user:
            raise AuthenticationException(message="Account is inactive.")
        new = RefreshToken.for_user(user)
        response = Response({"access": str(new.access_token)})
        utils.set_refresh_cookie(response, str(new))
        return response


class LogoutView(_AuthPublic):
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        utils.clear_refresh_cookie(response)
        return response


class LogoutAllView(APIView):
    def post(self, request):
        utils.blacklist_all_tokens(request.user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        utils.clear_refresh_cookie(response)
        return response


class ChangePasswordView(APIView):
    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if not request.user.check_password(s.validated_data["current_password"]):
            raise AuthenticationException(message="Current password is incorrect.")
        request.user.set_password(s.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        utils.blacklist_all_tokens(request.user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        utils.clear_refresh_cookie(response)
        return response


class PasswordResetRequestView(_AuthPublic):
    """Always answers the same way, so it cannot be used to discover which emails are registered."""

    def post(self, request):
        import logging

        from auths.tokens import send_reset_email
        from users.models import User

        email = str(request.data.get("email", "")).strip().lower()
        user = (
            User.objects.filter(email__iexact=email, is_active=True, deleted_at__isnull=True).first()
            if email else None
        )
        if user:
            try:
                send_reset_email(user)
            except Exception:  # noqa: BLE001 - a mail outage must look the same as success
                logging.getLogger("auths").exception("reset email failed")
        return Response({"sent": True})


class PasswordResetConfirmView(_AuthPublic):
    def post(self, request):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.utils import timezone
        from rest_framework.exceptions import ValidationError

        from auths.tokens import user_from_reset

        data = request.data
        user = user_from_reset(str(data.get("uid", "")), str(data.get("token", "")))
        if user is None:
            raise ValidationException(code="INVALID_TOKEN", message="This reset link is invalid or has expired.")
        password = str(data.get("password", ""))
        try:
            validate_password(password, user)
        except DjangoValidationError as e:
            raise ValidationError({"password": list(e.messages)})
        user.set_password(password)
        if not user.email_verified_at:  # receiving the email proves the address is theirs
            user.email_verified_at = timezone.now()
        user.save(update_fields=["password", "email_verified_at"])
        utils.blacklist_all_tokens(user)  # sign out everywhere, including whoever knew the old password
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifyEmailView(_AuthPublic):
    def post(self, request):
        from django.utils import timezone

        from auths.tokens import read_token
        from users.models import User

        data = read_token(str(request.data.get("token", "")))
        user = User.objects.filter(pk=data["uid"], email=data["email"]).first() if data else None
        if not user:
            raise ValidationException(code="INVALID_TOKEN", message="Link is invalid or expired.")
        if not user.email_verified_at:
            user.email_verified_at = timezone.now()
            user.save(update_fields=["email_verified_at"])
        return Response({"verified": True})


class ResendVerificationView(APIView):
    throttle_classes = [AuthRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        from auths.tokens import send_verification_email

        if not request.user.email_verified_at:
            send_verification_email(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)  # same answer either way


class WsTicketView(APIView):
    def post(self, request):
        if not request.user.email_verified_at:
            raise ForbiddenException(code="EMAIL_NOT_VERIFIED", message="Email is not verified.")
        ticket = utils.issue_ws_ticket(request.user)
        return Response({"ticket": ticket, "ws_url": settings.WS_GATEWAY_URL})
