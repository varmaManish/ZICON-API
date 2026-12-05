from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()
USER_FIELD_NAMES = {f.name for f in User._meta.fields}


class UserProfileSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            f
            for f in ("id", "email", "role", "tier", "is_staff", "date_joined")
            if f in USER_FIELD_NAMES
        ]


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def create(self, validated_data: dict):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
        )