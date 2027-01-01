"""Short-lived PostgreSQL transactions with optional tenant context."""

import os
from contextlib import closing, contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor

from app.config import Config


def get_connection(*, connect_timeout=5, statement_timeout=None):
    options = {"connect_timeout": connect_timeout}
    if os.getenv("APP_ENV", "production").lower() == "production":
        options["gssencmode"] = "disable"  # Use TLS rather than GSS encryption.
    if statement_timeout is not None:
        options["options"] = f"-c statement_timeout={statement_timeout}"
    if Config.DATABASE_URL:
        return psycopg2.connect(Config.DATABASE_URL, **options)
    return psycopg2.connect(
        host=Config.DB_HOST, port=Config.DB_PORT, dbname=Config.DB_NAME,
        user=Config.DB_USER, password=Config.DB_PASSWORD,
        sslmode=Config.DB_SSLMODE, **options,
    )


def probe_database():
    with closing(get_connection(connect_timeout=2, statement_timeout=1500)) as conn:
        conn.set_session(readonly=True, autocommit=False)
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()


@contextmanager
def transaction(user_id=None):
    with closing(get_connection()) as conn:
        conn.set_session(isolation_level="READ COMMITTED")
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cursor:
            if user_id is not None:
                cursor.execute("SELECT set_config('app.current_user_id', %s, true)", (str(user_id),))
            yield cursor


def query(sql, params=None):
    return uquery(None, sql, params)


def query_one(sql, params=None):
    return uquery_one(None, sql, params)


def uquery(user_id, sql, params=None):
    with transaction(user_id) as cursor:
        cursor.execute(sql, params or ())
        return [dict(row) for row in cursor.fetchall()]


def uquery_one(user_id, sql, params=None):
    with transaction(user_id) as cursor:
        cursor.execute(sql, params or ())
        row = cursor.fetchone()
        return dict(row) if row is not None else None


def execute(sql, params=None):
    return uexecute(None, sql, params)


def execute_returning(sql, params=None):
    return uexecute_returning(None, sql, params)


def uexecute(user_id, sql, params=None):
    with transaction(user_id) as cursor:
        cursor.execute(sql, params or ())
        return cursor.rowcount


def uexecute_returning(user_id, sql, params=None):
    return uquery_one(user_id, sql, params)
