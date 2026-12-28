from celery import shared_task
from django.utils import timezone

from users.models import User


@shared_task
def purge_deleted_accounts():
    """Daily: permanently remove accounts deleted more than 30 days ago (see users/purge.py)."""
    from users.purge import purge_deleted_accounts as run

    return run()


@shared_task
def downgrade_expired_pro():
    return User.objects.filter(tier="PRO", tier_expires_at__lt=timezone.now()).update(
        tier="FREE", tier_expires_at=None
    )
