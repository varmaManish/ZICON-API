import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from apps.accounts.managers import UserManager


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        TRADER = "TRADER", "Trader"

    class Tier(models.TextChoices):
        FREE = "FREE", "Free"
        PRO = "PRO", "Pro"

    username = None
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.TRADER)
    tier = models.CharField(max_length=16, choices=Tier.choices, default=Tier.FREE)
    tier_expires_at = models.DateTimeField(null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = "accounts_user"

    def __str__(self) -> str:
        return f"{self.email} ({self.role}/{self.tier})"


class UserPreference(models.Model):
    class Theme(models.TextChoices):
        DARK = "DARK", "Dark"
        LIGHT = "LIGHT", "Light"

    class PriceFormat(models.TextChoices):
        AUTO = "AUTO", "Auto"
        FIXED_2 = "FIXED_2", "2 Decimals"
        FIXED_4 = "FIXED_4", "4 Decimals"
        FIXED_8 = "FIXED_8", "8 Decimals"

    class ChartType(models.TextChoices):
        CANDLES = "CANDLES", "Candles"
        LINE = "LINE", "Line"
        AREA = "AREA", "Area"
        HEIKIN_ASHI = "HEIKIN_ASHI", "Heikin-Ashi"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="preference")
    theme = models.CharField(max_length=16, choices=Theme.choices, default=Theme.DARK)
    timezone = models.CharField(max_length=64, default="UTC")
    price_format = models.CharField(
        max_length=16, choices=PriceFormat.choices, default=PriceFormat.AUTO
    )
    default_chart_type = models.CharField(
        max_length=16, choices=ChartType.choices, default=ChartType.CANDLES
    )
    default_layout = models.ForeignKey(
        "workspace.ChartLayout",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        db_table = "accounts_user_preference"

    def __str__(self) -> str:
        return f"Preferences({self.user.email})"