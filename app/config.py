import os
from dotenv import load_dotenv

# Load .env from project root (two levels up from this file)
load_dotenv()

class Config:
    DB_HOST     = os.getenv("DB_HOST",     "localhost")
    DB_PORT     = os.getenv("DB_PORT",     "5432")
    DB_NAME     = os.getenv("DB_NAME",     "revenueguard")
    DB_USER     = os.getenv("DB_USER",     "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
    SECRET_KEY  = os.getenv("SECRET_KEY",  "revenueguard-secret-2026")
    DEBUG       = os.getenv("FLASK_DEBUG", "true").lower() == "true"

    @property
    def DATABASE_URL(self):
        return (
            f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )
