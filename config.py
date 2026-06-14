"""PsyMed Edge Server — Flask configuration."""
import os
from decouple import config

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = config("EDGE_SECRET_KEY", default="dev-insecure-key-change-me")
    DEBUG = config("EDGE_DEBUG", default=True, cast=bool)

    SQLALCHEMY_DATABASE_URI = config(
        "EDGE_DATABASE_URL",
        default=f"sqlite:///{os.path.join(BASE_DIR, 'edge.sqlite3')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CENTRAL_BACKEND_URL = config("CENTRAL_BACKEND_URL", default="http://localhost:8080")
    CENTRAL_BACKEND_SERVICE_TOKEN = config("CENTRAL_BACKEND_SERVICE_TOKEN", default="")
    DEVICE_TOKEN_SALT = config("DEVICE_TOKEN_SALT", default="dev-salt")
    READING_RATE_LIMIT_SECONDS = config("READING_RATE_LIMIT_SECONDS", default=5, cast=int)
    SYNC_RETRY_MAX_ATTEMPTS = config("SYNC_RETRY_MAX_ATTEMPTS", default=10, cast=int)
    DISCONNECT_TIMEOUT_SECONDS = config("DISCONNECT_TIMEOUT_SECONDS", default=90, cast=int)
    DAILY_SUMMARY_RETENTION_DAYS = config("DAILY_SUMMARY_RETENTION_DAYS", default=365, cast=int)
    READING_RETENTION_DAYS = config("READING_RETENTION_DAYS", default=30, cast=int)
