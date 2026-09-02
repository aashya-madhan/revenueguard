"""
Database helpers — psycopg2 wrappers.

Every public helper comes in two flavours:
  query()      / query_one()       — raw SQL, caller supplies full WHERE clause
  uquery()     / uquery_one()      — sets app.current_user_id for the session
                                     so all VIEWs are automatically tenant-scoped
  execute()                        — INSERT / UPDATE / DELETE, returns row count
  execute_returning()              — INSERT … RETURNING *, returns the new row
"""
from __future__ import annotations
import psycopg2
import psycopg2.extras
from app.config import Config

_cfg = Config()


# ── connection ────────────────────────────────────────────────────────────────

def get_connection():
    return psycopg2.connect(
        host=_cfg.DB_HOST,
        port=_cfg.DB_PORT,
        dbname=_cfg.DB_NAME,
        user=_cfg.DB_USER,
        password=_cfg.DB_PASSWORD,
    )


# ── low-level helpers ─────────────────────────────────────────────────────────

def query(sql: str, params=None) -> list[dict]:
    """Execute a SELECT and return a list of plain dicts."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]


def query_one(sql: str, params=None) -> dict | None:
    """Execute a SELECT and return the first row as a dict, or None."""
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params=None) -> int:
    """Execute a DML statement (INSERT/UPDATE/DELETE). Returns rowcount."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            conn.commit()
            return cur.rowcount


def execute_returning(sql: str, params=None) -> dict | None:
    """Execute an INSERT … RETURNING * and return the new row as a dict."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            conn.commit()
            row = cur.fetchone()
            return dict(row) if row else None


# ── tenant-scoped helpers ─────────────────────────────────────────────────────

def _set_user_context(cur, user_id: int) -> None:
    """
    Write the current user id into a session-local GUC so all views that
    reference current_setting('app.current_user_id') are automatically
    filtered to this tenant's data.
    """
    cur.execute("SET LOCAL app.current_user_id = %s", (str(user_id),))


def uquery(user_id: int, sql: str, params=None) -> list[dict]:
    """
    Run a SELECT inside a transaction with app.current_user_id set.
    Use this for every query that touches a view or needs tenant isolation.
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            _set_user_context(cur, user_id)
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]


def uquery_one(user_id: int, sql: str, params=None) -> dict | None:
    rows = uquery(user_id, sql, params)
    return rows[0] if rows else None


def uexecute(user_id: int, sql: str, params=None) -> int:
    """
    Run a DML statement with app.current_user_id set.
    Commits automatically.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            _set_user_context(cur, user_id)
            cur.execute(sql, params or ())
            conn.commit()
            return cur.rowcount


def uexecute_returning(user_id: int, sql: str, params=None) -> dict | None:
    """Run an INSERT … RETURNING * with tenant context. Returns new row."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            _set_user_context(cur, user_id)
            cur.execute(sql, params or ())
            conn.commit()
            row = cur.fetchone()
            return dict(row) if row else None
