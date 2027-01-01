"""Dedicated Alembic environment for FinAnalytics V4 neutral financial core.

Uses `version_table="v4_alembic_version"` so V4 migrations can NEVER collide with or
accidentally execute on V3's historical `alembic_version` chain.

For SQLite migrations that recreate parent tables (SQLite 12-step ALTER TABLE procedure),
disables `PRAGMA foreign_keys` strictly outside the migration transaction, runs the
migration atomically, re-enables `PRAGMA foreign_keys=ON`, and verifies `PRAGMA foreign_key_check`.
"""
from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, inspect

config = context.config


def _run_on_connection(connection) -> None:
    is_sqlite = connection.dialect.name == "sqlite"
    if connection.in_transaction():
        raise RuntimeError("V4 migration requires a dedicated idle connection.")
    if is_sqlite:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
    try:
        with connection.begin():
            if is_sqlite:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            # Guard the target after acquiring the lock, including direct Alembic invocations.
            from backend.domains.v4_ledger.schema import V4_ALLOWED_TABLES
            tables = set(inspect(connection).get_table_names())
            if tables - V4_ALLOWED_TABLES:
                raise RuntimeError("V4 migration refused on non-V4 or mixed database.")
            if tables and "v4_alembic_version" not in tables:
                raise RuntimeError("V4 migration requires a recognized revision.")
            context.configure(
                connection=connection,
                target_metadata=None,
                version_table="v4_alembic_version",
                render_as_batch=True,
            )
            context.run_migrations()
            if is_sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
                raise RuntimeError("V4 migration foreign key check failed.")
    finally:
        if is_sqlite:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


def run_migrations_online() -> None:
    url = config.get_main_option("sqlalchemy.url")
    connectable = config.attributes.get("connection")

    if connectable is not None:
        _run_on_connection(connectable)
        return

    engine = create_engine(url, future=True)
    try:
        with engine.connect() as connection:
            _run_on_connection(connection)
    finally:
        engine.dispose()


run_migrations_online()
