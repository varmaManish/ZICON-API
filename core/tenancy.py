"""Per-user tenancy: one Postgres schema per user (the Postgres analogue of OctaNet's per-company
database + `USE <db>`).

Shared (public schema):  users, symbols, candles, audit log, contact messages, token blacklist.
Tenant (schema tenant_<user uuid>):  watchlists, chart layouts, drawings, user preferences.

How a request is routed
  1. DRF authenticates the user (public schema).
  2. TenantScopedMixin.initial() runs `SET search_path TO "tenant_<id>", public` (OctaNet: switch_db).
  3. Tenant tables are found in the user's schema; shared tables (user, symbol) fall through to public.
  4. finalize_response() puts the search_path back to public.

How tables get there
  * `migrate` (public) skips tenant models; `tenant_migrate` / provision_tenant() applies them inside
    each user's schema, each schema keeping its own django_migrations history.
"""
import contextvars
import uuid
from contextlib import contextmanager

from django.core.management import call_command
from django.db import connection

TENANT_APPS = {"workspace"}
TENANT_MODELS = {("users", "userpreference")}  # a tenant model that lives in a shared app

_schema: contextvars.ContextVar[str | None] = contextvars.ContextVar("tenant_schema", default=None)
_known_schemas: set[str] = set()


def schema_name(user_id) -> str:
    """tenant_<32 hex>. Going through uuid.UUID guarantees a safe SQL identifier."""
    return "tenant_" + uuid.UUID(str(user_id)).hex


def current_schema() -> str | None:
    return _schema.get()


def _apply_search_path(schema: str | None):
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cur:
        cur.execute(f'SET search_path TO "{schema}", public' if schema else "SET search_path TO public")


@contextmanager
def tenant_context(schema: str):
    """Run a block with `schema` first in the search_path; restores whatever was active before."""
    token = _schema.set(schema)
    _apply_search_path(schema)
    try:
        yield
    finally:
        _schema.reset(token)
        _apply_search_path(_schema.get())


def schema_exists(schema: str) -> bool:
    if schema in _known_schemas:
        return True
    with connection.cursor() as cur:
        cur.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", [schema])
        found = cur.fetchone() is not None
    if found:
        _known_schemas.add(schema)
    return found


def provision_tenant(user_id) -> str:
    """Create the user's schema and bring its tables up to date. Safe to call repeatedly."""
    schema = schema_name(user_id)
    with connection.cursor() as cur:
        cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        # The schema keeps its OWN migration history. Creating the table up front stops Django from
        # seeing public.django_migrations through the search_path and recording into it instead.
        cur.execute(
            f'CREATE TABLE IF NOT EXISTS "{schema}".django_migrations '
            "(LIKE public.django_migrations INCLUDING ALL)"
        )
    with tenant_context(schema):
        for app in ("users", "workspace"):  # one call per app: migrate's 2nd positional is a migration name
            call_command("migrate", app, interactive=False, verbosity=0)
    _known_schemas.add(schema)
    return schema


def ensure_tenant(user_id) -> str:
    """Return the user's schema, creating it first for accounts that predate tenancy."""
    schema = schema_name(user_id)
    if not schema_exists(schema):
        provision_tenant(user_id)
    return schema


def drop_tenant(user_id):
    """Remove all of a user's personal data (account-deletion purge)."""
    schema = schema_name(user_id)
    with connection.cursor() as cur:
        cur.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    _known_schemas.discard(schema)


class TenantRouter:
    """Decides where each migration operation may run.

    No tenant active  -> only shared models are created.
    Tenant active     -> only tenant models are created (shared ones are recorded as applied but skipped).
    """

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if connection.vendor != "postgresql":
            return None  # e.g. SQLite: no schemas, keep everything together
        is_tenant = app_label in TENANT_APPS or (app_label, model_name) in TENANT_MODELS
        return is_tenant if current_schema() else not is_tenant


class TenantScopedMixin:
    """For DRF views that read or write tenant data. Put it first in the base-class list."""

    _tenant_cm = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)  # authentication + permissions run first
        user = request.user
        if user and user.is_authenticated and connection.vendor == "postgresql":
            self._tenant_cm = tenant_context(ensure_tenant(user.pk))
            self._tenant_cm.__enter__()

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if self._tenant_cm is not None:
            self._tenant_cm.__exit__(None, None, None)
            self._tenant_cm = None
        return response
