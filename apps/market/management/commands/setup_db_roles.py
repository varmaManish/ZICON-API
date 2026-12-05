from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Apply least-privilege PostgreSQL grants for poller_rw (no DELETE on market_candle)."

    def handle(self, *args, **options):
        statements = [
            "GRANT CONNECT ON DATABASE market_db TO poller_rw;",
            "GRANT USAGE ON SCHEMA public TO poller_rw;",
            "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM poller_rw;",
            "GRANT SELECT ON TABLE market_symbol TO poller_rw;",
            "GRANT SELECT, INSERT, UPDATE ON TABLE market_candle TO poller_rw;",
        ]
        with connection.cursor() as cursor:
            for sql in statements:
                cursor.execute(sql)
        self.stdout.write(self.style.SUCCESS("Configured least-privilege permissions for poller_rw."))