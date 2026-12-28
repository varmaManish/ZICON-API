"""Atomic tier-limit enforcement: lock the user row, count, then let the caller insert."""
from contextlib import contextmanager

from django.db import transaction

from core.exceptions import TierLimitExceeded
from core.tiers import limits_for
from users.models import User


@contextmanager
def enforce_limit(user, key: str, current_count):
    """
    with enforce_limit(user, "watchlists", lambda: user.watchlists.count()):
        Watchlist.objects.create(...)   # inside the lock, so parallel requests serialise

    Everything inside the `with` runs in one transaction holding select_for_update() on the user.
    """
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        limit = limits_for(locked.tier).get(key)
        if limit is not None and current_count() >= limit:
            raise TierLimitExceeded(
                message=f"{locked.tier} plan allows at most {limit} ({key.replace('_', ' ')}).",
                details={"limit": limit, "resource": key},
            )
        yield
