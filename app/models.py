"""
User model for Flask-Login.
Loads the user from the database by primary key.
"""
from __future__ import annotations
from flask_login import UserMixin
from app import login_manager
from app.db import query_one


class User(UserMixin):
    """Thin wrapper around the users table row."""

    def __init__(self, row: dict):
        self.id           = row["user_id"]       # Flask-Login requires .id
        self.user_id      = row["user_id"]
        self.full_name    = row["full_name"]
        self.email        = row["email"]
        self.company_name = row.get("company_name") or ""
        self.password_hash = row["password_hash"]
        self.created_at   = row.get("created_at")

    # Flask-Login calls get_id() to store/retrieve from session
    def get_id(self) -> str:
        return str(self.user_id)

    @staticmethod
    def get_by_id(user_id: int) -> "User | None":
        row = query_one(
            "SELECT * FROM users WHERE user_id = %s", (user_id,)
        )
        return User(row) if row else None

    @staticmethod
    def get_by_email(email: str) -> "User | None":
        row = query_one(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(%s)", (email,)
        )
        return User(row) if row else None

    def initials(self) -> str:
        """Return up to 2 initials for the avatar bubble."""
        parts = self.full_name.strip().split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return self.full_name[:2].upper() if self.full_name else "??"


@login_manager.user_loader
def load_user(user_id: str) -> "User | None":
    try:
        return User.get_by_id(int(user_id))
    except (ValueError, TypeError):
        return None
