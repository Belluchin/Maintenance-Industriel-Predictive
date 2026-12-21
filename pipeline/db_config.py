"""Shared validation for PostgreSQL connection configuration."""

import os


def require_database_url(environ=None):
    environ = os.environ if environ is None else environ
    value = environ.get("DATABASE_URL", "").strip()
    if not value:
        raise ValueError("DATABASE_URL must be configured.")
    if not value.startswith(("postgresql://", "postgres://")):
        raise ValueError("DATABASE_URL must use a PostgreSQL URI.")
    return value


def ssl_mode(environ=None):
    environ = os.environ if environ is None else environ
    mode = environ.get("DB_SSLMODE", "prefer").strip().lower()
    if mode not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
        raise ValueError("DB_SSLMODE is not a supported PostgreSQL SSL mode.")
    return mode
