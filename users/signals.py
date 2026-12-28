from django.db import connection
from django.db.models.signals import post_save
from django.dispatch import receiver

from core.tenancy import provision_tenant
from users.models import User


@receiver(post_save, sender=User)
def create_tenant_for_new_user(sender, instance, created, **kwargs):
    """Every new account (trader, admin, createsuperuser...) gets its own schema straight away."""
    if created and connection.vendor == "postgresql":
        provision_tenant(instance.pk)
