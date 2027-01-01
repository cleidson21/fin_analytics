"""Dedicated Alembic environment for FinAnalytics V4 neutral financial core.

Uses `version_table="v4_alembic_version"` so V4 migrations can NEVER collide with or
accidentally execute on V3's historical `alembic_version` chain.
"""
from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, event

config = context.config


def run_migrations_online() -> None:
    url = config.get_main_option("sqlalchemy.url")
    connectable = config.attributes.get("connection")

    if connectable is not None:
        context.configure(
            connection=connectable,
            target_metadata=None,
            version_table="v4_alembic_version",
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(url, future=True)

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=None,
                version_table="v4_alembic_version",
                render_as_batch=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations_online()
