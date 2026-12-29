"""Manage restricted PostgreSQL database connections."""

from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

import psycopg
from psycopg.conninfo import make_conninfo

from it_support.config.settings import Settings, get_config


def connect_database(settings: Settings) -> psycopg.Connection[Any]:
    """Open a restricted PostgreSQL connection.

    Uses centralized database configuration and applies the backend
    database role. The caller manages transactions and connection closure.
    """
    if not settings.supabase_db_url:
        raise ValueError("Supabase database configuration is missing")

    connection = psycopg.connect(database_conninfo(settings.supabase_db_url))

    try:
        connection.execute("SET ROLE it_support_backend")
    except psycopg.Error:
        connection.close()
        raise

    return connection


def database_conninfo(database_url: str) -> str:
    """Normalize the shared database URL for synchronous and async clients."""
    config = get_config()
    parsed = urlsplit(database_url)
    if not parsed.hostname or not parsed.username or not parsed.path:
        raise ValueError("Invalid Supabase database configuration")

    parameters: dict[str, str] = {
        "host": parsed.hostname,
        "user": unquote(parsed.username),
        "password": unquote(parsed.password or ""),
        "dbname": parsed.path.lstrip("/"),
        **dict(parse_qsl(parsed.query, keep_blank_values=True)),
    }
    if parsed.port is not None:
        parameters["port"] = str(parsed.port)
    parameters.setdefault(
        "connect_timeout",
        config["database"]["connect_timeout_seconds"],
    )
    return make_conninfo(**parameters)
