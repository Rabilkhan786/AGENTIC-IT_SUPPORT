"""Manage restricted PostgreSQL database connections."""

from typing import Any

import psycopg

from it_support.config.settings import Settings, get_config


def connect_database(settings: Settings) -> psycopg.Connection[Any]:
    """Open a restricted PostgreSQL connection.

    Uses centralized database configuration and applies the backend
    database role. The caller manages transactions and connection closure.
    """
    config = get_config()

    if not settings.supabase_db_url:
        raise ValueError("Supabase database configuration is missing")

    connection = psycopg.connect(
        settings.supabase_db_url,
        connect_timeout=config["database"]["connect_timeout_seconds"],
    )

    try:
        connection.execute("SET ROLE it_support_backend")
    except psycopg.Error:
        connection.close()
        raise

    return connection