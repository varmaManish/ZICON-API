from rest_framework import serializers

from users.models import User, UserPreference


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "role", "tier", "tier_expires_at", "email_verified_at")
        read_only_fields = fields


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = ("theme", "timezone", "price_format", "default_chart_type")
