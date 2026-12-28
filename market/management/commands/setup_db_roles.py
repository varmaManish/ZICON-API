"""Create/refresh the least-privilege `poller_rw` role (docs/00-contract.md).

poller_rw: SELECT on symbol; SELECT/INSERT/UPDATE on candle; no DELETE.
Run after `migrate`: python manage.py setup_db_roles --password <pw>
"""
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Create the poller_rw Postgres role with least privilege."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="poller_rw")
        parser.add_argument("--role", default="poller_rw")

    def handle(self, *args, **opts):
        if connection.vendor != "postgresql":
            self.stdout.write("Not PostgreSQL; nothing to do.")
            return
        role, pw = opts["role"], opts["password"]
        db = connection.settings_dict["NAME"]
        with connection.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role])
            if cur.fetchone():
                cur.execute(f'ALTER ROLE "{role}" LOGIN PASSWORD %s', [pw])
            else:
                cur.execute(f'CREATE ROLE "{role}" LOGIN PASSWORD %s', [pw])
            cur.execute(f'GRANT CONNECT ON DATABASE "{db}" TO "{role}"')
            cur.execute(f'GRANT USAGE ON SCHEMA public TO "{role}"')
            cur.execute(f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{role}"')
            cur.execute(f'GRANT SELECT ON symbol TO "{role}"')
            cur.execute(f'GRANT SELECT, INSERT, UPDATE ON candle TO "{role}"')
        self.stdout.write(self.style.SUCCESS(f"Role {role} configured."))
