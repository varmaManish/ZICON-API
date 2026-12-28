"""Signed, time-limited email-verification tokens."""
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail

SALT = "email-verify"
MAX_AGE = 24 * 3600


def make_token(user) -> str:
    return signing.dumps({"uid": str(user.pk), "email": user.email}, salt=SALT)


def read_token(token: str) -> dict | None:
    try:
        return signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:  # includes SignatureExpired
        return None


RESET_EMAIL_MAX_AGE_HOURS = 1  # PASSWORD_RESET_TIMEOUT in settings is the real limit


def make_reset_link(user) -> str:
    """Django's reset token is bound to the current password hash, so it works exactly once."""
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={default_token_generator.make_token(user)}"


def user_from_reset(uid: str, token: str):
    """The user for a valid, unexpired, unused reset link; otherwise None."""
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_str
    from django.utils.http import urlsafe_base64_decode

    from users.models import User

    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), deleted_at__isnull=True, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist, User.MultipleObjectsReturned):
        return None
    return user if default_token_generator.check_token(user, token) else None


def send_reset_email(user):
    send_mail(
        "Reset your password",
        f"Someone asked to reset the password for this account.\n\nChoose a new one here:\n{make_reset_link(user)}\n\n"
        f"The link works once and expires in {RESET_EMAIL_MAX_AGE_HOURS} hour. "
        "If this wasn't you, ignore this email: your password stays the same.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def send_verification_email(user):
    link = f"{settings.FRONTEND_URL}/verify-email?token={make_token(user)}"
    send_mail(
        "Verify your email",
        f"Welcome! Confirm your email to enable live data:\n\n{link}\n\nThis link expires in 24 hours.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )
