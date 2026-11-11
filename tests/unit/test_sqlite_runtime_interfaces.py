"""Check effective SQL connection version, including the actual Health reader."""
import asyncio
import os
import sqlite3

import aiosqlite
from sqlalchemy import text

from test_goal_budget_certified_scope import certified_context
from test_health_read_only_wal import wal_context
from backend.database.health_read_only import health_read_only_session


def test_effective_sqlite_version_in_all_interfaces(wal_context):
    expected = os.environ.get('FINANALYTICS_EXPECTED_SQLITE_VERSION',sqlite3.sqlite_version)
    f = wal_context
    assert f.writer.execute('SELECT sqlite_version()').fetchone()[0] == expected
    with f.sessions() as db:
        assert db.execute(text('SELECT sqlite_version()')).scalar_one() == expected
    async def read():
        async with aiosqlite.connect(f.path.as_uri()+'?mode=ro',uri=True) as db:
            async with db.execute('SELECT sqlite_version()') as cursor:
                assert (await cursor.fetchone())[0] == expected
        async with health_read_only_session(f.url) as db:
            assert (await db.execute(text('SELECT sqlite_version()'))).scalar_one() == expected
    asyncio.run(read())
