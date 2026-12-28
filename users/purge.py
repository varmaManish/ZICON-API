"""Account-deletion purge: permanently remove personal data 30 days after a user deleted their account.

Lifecycle
  DELETE /me/            -> soft delete: deleted_at set, is_active False, all refresh tokens revoked.
                            The account cannot log in; data is kept for the grace period.
  purge_deleted_accounts -> daily Celery job; for accounts deleted > 30 days ago it removes
                            1. the user's whole tenant schema (watchlists, layouts, drawings, preferences),
                            2. contact-form messages sent from the user's email,
                            3. their refresh-token records,
                            4. the user row itself.
Admin accounts are never purged automatically: the audit log references them and must stay intact.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.tenancy import drop_tenant

log = logging.getLogger("users.purge")

GRACE_DAYS = 30


def purge_user(user) -> bool:
    """Irreversibly delete one user and everything personal. Returns False if the user is exempt."""
    from contact.models import ContactMessage
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    if user.role == "ADMIN":
        log.warning("not purging admin account %s (audit log references it)", user.pk)
        return False
    with transaction.atomic():
        drop_tenant(user.pk)  # first: the tenant tables hold FKs to the user row
        ContactMessage.objects.filter(email__iexact=user.email).delete()
        BlacklistedToken.objects.filter(token__user=user).delete()
        OutstandingToken.objects.filter(user=user).delete()
        user.delete()
    return True


def purge_deleted_accounts(now=None) -> int:
    from users.models import User

    cutoff = (now or timezone.now()) - timedelta(days=GRACE_DAYS)
    purged = 0
    for user in User.objects.filter(deleted_at__isnull=False, deleted_at__lt=cutoff):
        try:
            purged += purge_user(user)
        except Exception:  # noqa: BLE001 - one failing account must not block the rest
            log.exception("purge failed for user %s", user.pk)
    return purged
