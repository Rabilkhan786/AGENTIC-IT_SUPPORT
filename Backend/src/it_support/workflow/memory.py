"""Manage the optional durable LangGraph PostgreSQL checkpointer."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection
from psycopg.rows import dict_row

from it_support.config.settings import get_config, get_settings
from it_support.database import database_conninfo


def _checkpoint_serializer() -> JsonPlusSerializer:
    """Allow only the project model required by persisted workflow state."""
    return JsonPlusSerializer(
        pickle_fallback=False,
        allowed_msgpack_modules=[("it_support.workflow.state", "IntentClassification")],
    )


@asynccontextmanager
async def get_checkpointer(employee_id: str) -> AsyncIterator[AsyncPostgresSaver]:
    """Yield a restricted async checkpointer for an already-prepared database."""
    settings = get_settings()
    if not settings.supabase_db_url:
        raise ValueError("Supabase database configuration is missing")

    async with await AsyncConnection.connect(
        database_conninfo(settings.supabase_db_url),
        autocommit=True,
        prepare_threshold=0,
        row_factory=dict_row,
    ) as connection:
        await connection.execute("SET ROLE it_support_backend")
        await connection.execute("SET search_path TO private, public")
        await connection.execute(
            "SELECT set_config('app.employee_id', %s, false)",
            (employee_id,),
        )
        yield AsyncPostgresSaver(
            connection,
            serde=_checkpoint_serializer(),
        )


async def prepare_checkpoint_database() -> None:
    """Create LangGraph checkpoint tables outside normal request processing.

    This function is intentionally not called during application startup or an
    employee request. It reuses SUPABASE_DB_URL only for this explicit setup
    operation and does not switch to the restricted runtime role.
    """
    settings = get_settings()
    if not settings.supabase_db_url:
        raise ValueError("Supabase database configuration is missing")

    async with await AsyncConnection.connect(
        database_conninfo(settings.supabase_db_url),
        autocommit=True,
        prepare_threshold=0,
        row_factory=dict_row,
    ) as connection:
        permission = await connection.execute(
            """
            SELECT current_user AS role,
                   has_schema_privilege(current_user, 'private', 'CREATE')
                   AS can_create_checkpoint_tables
            """
        )
        row = await permission.fetchone()
        if row is None or not row["can_create_checkpoint_tables"]:
            role = row["role"] if row is not None else "unknown"
            raise PermissionError(
                "SUPABASE_DB_URL role "
                f"{role!r} lacks CREATE permission on schema private; "
                "checkpoint initialization was not attempted"
            )

        await connection.execute("SET search_path TO private, public")
        checkpointer = AsyncPostgresSaver(
            connection,
            serde=_checkpoint_serializer(),
        )
        await checkpointer.setup()
        action_table = await connection.execute(
            "SELECT to_regclass('private.action_requests') IS NOT NULL AS exists"
        )
        action_table_row = await action_table.fetchone()
        has_action_requests = bool(action_table_row and action_table_row["exists"])

        async with connection.transaction():
            await connection.execute(
                "REVOKE ALL ON private.checkpoint_migrations FROM PUBLIC, anon, authenticated"
            )
            await connection.execute(
                "REVOKE ALL ON private.checkpoints FROM PUBLIC, anon, authenticated"
            )
            await connection.execute(
                "REVOKE ALL ON private.checkpoint_blobs FROM PUBLIC, anon, authenticated"
            )
            await connection.execute(
                "REVOKE ALL ON private.checkpoint_writes FROM PUBLIC, anon, authenticated"
            )
            await connection.execute(
                "GRANT USAGE ON SCHEMA private TO it_support_backend"
            )
            await connection.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON "
                "private.checkpoints, private.checkpoint_blobs, private.checkpoint_writes "
                "TO it_support_backend"
            )
            for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                predicate = f"""
                        EXISTS (
                            SELECT 1
                            FROM public.issues AS i
                            JOIN public.conversations AS c
                              ON c.id = i.conversation_id
                            WHERE i.thread_id = {table}.thread_id
                              AND c.employee_id =
                                  nullif(current_setting('app.employee_id', true), '')::uuid
                        )"""
                if has_action_requests:
                    predicate += f"""
                        OR EXISTS (
                            SELECT 1
                            FROM private.action_requests AS a
                            JOIN public.tickets AS t ON t.id = a.ticket_id
                            JOIN public.issues AS i ON i.id = t.issue_id
                            JOIN public.conversations AS c ON c.id = i.conversation_id
                            WHERE a.thread_id = {table}.thread_id
                              AND a.requester_id =
                                  nullif(current_setting('app.employee_id', true), '')::uuid
                              AND c.employee_id = a.requester_id
                        )"""
                await connection.execute(
                    f"ALTER TABLE private.{table} ENABLE ROW LEVEL SECURITY"
                )
                await connection.execute(
                    f"ALTER TABLE private.{table} FORCE ROW LEVEL SECURITY"
                )
                await connection.execute(
                    f"DROP POLICY IF EXISTS {table}_owned_issue_thread ON private.{table}"
                )
                await connection.execute(
                    f"DROP POLICY IF EXISTS {table}_owned_threads ON private.{table}"
                )
                await connection.execute(
                    f"""
                    CREATE POLICY {table}_owned_threads
                        ON private.{table}
                        FOR ALL
                        TO it_support_backend
                        USING ({predicate}
                        )
                        WITH CHECK ({predicate}
                        )
                    """
                )


def checkpointing_enabled() -> bool:
    """Return whether durable checkpoints were explicitly enabled after setup."""
    return bool(get_config().get("checkpointing", {}).get("enabled", False))
