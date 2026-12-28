from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from users.models import User


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email already registered.", code="EMAIL_TAKEN")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, data):
        from django.conf import settings
        from django.utils import timezone

        from auths.tokens import send_verification_email

        from django.db import transaction

        verified = timezone.now() if settings.AUTO_VERIFY_EMAIL else None
        # One transaction: if the user's schema cannot be created, no half-made account is left behind.
        # (users.signals creates the tenant schema as part of the user insert.)
        with transaction.atomic():
            user = User.objects.create_user(
                email=data["email"], password=data["password"], email_verified_at=verified)
        if not verified:
            send_verification_email(user)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["email"].lower(),
            password=attrs["password"],
        )
        if user is None or user.deleted_at is not None:
            raise serializers.ValidationError(
                {"detail": "Invalid email or password."}, code="INVALID_CREDENTIALS"
            )
        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value
