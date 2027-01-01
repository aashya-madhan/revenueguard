"""Serve the real application against an explicitly disposable browser-test database."""

import os
import secrets
from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2.extensions import parse_dsn
from werkzeug.serving import make_server


def main():
    dsn = os.environ.get("REVENUEGUARD_TEST_DSN")
    if os.environ.get("REVENUEGUARD_TEST_ISOLATED") != "1" or not dsn:
        raise SystemExit("Explicit isolated PostgreSQL settings are required.")
    settings = parse_dsn(dsn)
    host = settings.get("host")
    if (host != "127.0.0.1" or settings.get("hostaddr", host) != host
            or settings.get("service") or not settings.get("port", "").isdigit()
            or not settings.get("dbname", "").startswith("rg_browser_")):
        raise SystemExit("Use an empty loopback database named rg_browser_* with an explicit port.")
    port = int(os.environ["PORT"])
    schema = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"
    with closing(psycopg2.connect(dsn, connect_timeout=2)) as conn, conn, conn.cursor() as cursor:
        cursor.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
                WHERE n.nspname NOT IN ('pg_catalog','information_schema')
                  AND n.nspname NOT LIKE 'pg_toast%%'
            )
        """)
        if cursor.fetchone()[0]:
            raise SystemExit("The browser test database must be empty.")
        cursor.execute("SET search_path TO public")
        cursor.execute(schema.read_text(encoding="utf-8-sig"))

    os.environ.update(DATABASE_URL=dsn, APP_ENV="development", FLASK_DEBUG="false",
                      SECRET_KEY=secrets.token_hex(32))
    from app import create_app

    app = create_app()

    @app.get("/__revenueguard_browser_test__")
    def browser_test_marker():
        return "isolated synthetic RevenueGuard test"

    make_server("127.0.0.1", port, app).serve_forever()


if __name__ == "__main__":
    main()
