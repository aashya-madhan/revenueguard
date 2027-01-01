import os
import secrets

from dotenv import load_dotenv
from psycopg2 import ProgrammingError
from psycopg2.extensions import parse_dsn

load_dotenv()


class Config:
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "revenueguard")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_SSLMODE = os.getenv("DB_SSLMODE", "prefer")
    DATABASE_URL = os.getenv("DATABASE_URL")

    @classmethod
    def validate_database_tls(cls):
        try:
            settings = parse_dsn(cls.DATABASE_URL) if cls.DATABASE_URL else {
                "host": cls.DB_HOST, "sslmode": cls.DB_SSLMODE,
            }
        except ProgrammingError:
            raise RuntimeError("Invalid production database configuration.") from None

        host = settings.get("host", "")
        hostaddr = settings.get("hostaddr", "")
        if (not host or host.startswith("/") or "," in host or "," in hostaddr
                or settings.get("service")):
            raise RuntimeError("Configure one explicit production database TCP host.")
        if settings.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
            raise RuntimeError("Configure explicit production database TLS (prefer verify-full).")

    @classmethod
    def web_settings(cls):
        environment = os.getenv("APP_ENV", "production").lower()
        if environment not in {"production", "development"}:
            raise RuntimeError("APP_ENV must be production or development.")
        production = environment == "production"
        key = os.getenv("SECRET_KEY", "").strip()
        unsafe = len(key) < 32 or len(set(key)) < 12 or key.lower().startswith(
            ("change", "replace", "your-", "revenueguard-")
        )
        if production and unsafe:
            raise RuntimeError("Configure a randomly generated production signing key.")
        if production:
            cls.validate_database_tls()
        return {
            "SECRET_KEY": secrets.token_hex(32) if unsafe else key,
            "DEBUG": not production and os.getenv("FLASK_DEBUG", "").lower() == "true",
            "SESSION_COOKIE_HTTPONLY": True,
            "SESSION_COOKIE_SAMESITE": "Lax",
            "SESSION_COOKIE_SECURE": production,
            "REMEMBER_COOKIE_HTTPONLY": True,
            "REMEMBER_COOKIE_SAMESITE": "Lax",
            "REMEMBER_COOKIE_SECURE": production,
            "MAX_CONTENT_LENGTH": 64 * 1024,
        }
