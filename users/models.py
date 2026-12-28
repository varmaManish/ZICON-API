import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        extra.setdefault("username", email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role="ADMIN")
        return self._create(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        TRADER = "TRADER", "Trader"

    class Tier(models.TextChoices):
        FREE = "FREE", "Free"
        PRO = "PRO", "Pro"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.TRADER)
    tier = models.CharField(max_length=4, choices=Tier.choices, default=Tier.FREE)
    tier_expires_at = models.DateTimeField(null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        db_table = "user"


class UserPreference(models.Model):
    class Theme(models.TextChoices):
        DARK = "DARK", "Dark"
        LIGHT = "LIGHT", "Light"

    class ChartType(models.TextChoices):
        CANDLES = "CANDLES", "Candles"
        LINE = "LINE", "Line"
        AREA = "AREA", "Area"
        HEIKIN_ASHI = "HEIKIN_ASHI", "Heikin Ashi"

    # Tenant table (per-user schema): DO_NOTHING keeps user.delete() from querying it in the shared schema.
    user = models.OneToOneField(User, on_delete=models.DO_NOTHING, related_name="preferences")
    theme = models.CharField(max_length=5, choices=Theme.choices, default=Theme.DARK)
    timezone = models.CharField(max_length=64, default="UTC")
    price_format = models.CharField(max_length=10, default="AUTO")
    default_chart_type = models.CharField(
        max_length=12, choices=ChartType.choices, default=ChartType.CANDLES
    )

    class Meta:
        db_table = "user_preference"
