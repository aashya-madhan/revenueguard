"""
Database helper – thin wrapper around psycopg2.
Returns plain dicts so the Flask routes stay clean.
Requires Python 3.9+ (uses Optional / List from typing for compatibility).
"""
from __future__ import annotations
import psycopg2
import psycopg2.extras
from app.config import Config

_cfg = Config()


def get_connection():
    return psycopg2.connect(
        host=_cfg.DB_HOST,
        port=_cfg.DB_PORT,
        dbname=_cfg.DB_NAME,
        user=_cfg.DB_USER,
        password=_cfg.DB_PASSWORD,
    )


def query(sql: str, params=None) -> list[dict]:
    """Execute a SELECT and return a list of dicts."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(row) for row in cur.fetchall()]


def query_one(sql: str, params=None) -> dict | None:
    """Execute a SELECT and return a single dict (or None)."""
    rows = query(sql, params)
    return rows[0] if rows else None
