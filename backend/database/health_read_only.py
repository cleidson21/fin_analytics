"""Request-local, disposable-only SQLite reader. WAL is deliberately refused."""
from contextlib import asynccontextmanager
from pathlib import Path
import sqlite3

import aiosqlite
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.database.disposable import require_disposable_sqlite_url


def _rollback_file_identity(path: Path) -> tuple[int, int]:
    # A read-only SQLite connection can still create/use shared-memory files for
    # WAL. Reject WAL and recovery sidecars before opening SQLite. Never use
    # immutable=1, which could ignore committed WAL frames.
    if any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise RuntimeError('Read-only Health requires a quiescent rollback-journal database')
    with path.open('rb') as source:
        header = source.read(20)
    if header[:16] != b'SQLite format 3\x00' or header[18:20] != b'\x01\x01':
        raise RuntimeError('Unsupported read-only SQLite journal state')
    metadata = path.stat()
    return metadata.st_dev, metadata.st_ino


def _authorize_read(action, first, second, database, trigger):
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
               sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_RECURSIVE}
    if action == sqlite3.SQLITE_FUNCTION and second == 'load_extension':
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA:
        metadata = {'read_uncommitted', 'query_only', 'database_list', 'table_info',
                    'table_xinfo', 'index_list', 'index_info', 'foreign_key_list'}
        return sqlite3.SQLITE_OK if first in metadata and second is None else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


@asynccontextmanager
async def health_read_only_session(database_url):
    """Own one read transaction and dispose its engine on every exit path.

    Trusted filesystem and quiescent rollback-journal state are prerequisites.
    Pre/post checks detect changes, not an atomic filesystem/SQLite open lock.
    Operational paths remain prohibited by the disposable-root boundary.
    """
    path = require_disposable_sqlite_url(database_url, allow_memory=False)
    identity = _rollback_file_identity(path)

    async def connect():
        checked = require_disposable_sqlite_url(database_url, allow_memory=False)
        if checked != path or _rollback_file_identity(path) != identity:
            raise RuntimeError('Read-only database identity changed')
        connection = await aiosqlite.connect(path.as_uri() + '?mode=ro', uri=True)
        try:
            if _rollback_file_identity(path) != identity:
                raise RuntimeError('Read-only database identity changed during open')
            async with connection.execute('PRAGMA query_only=ON'):
                pass
            await connection.set_authorizer(_authorize_read)
            return connection
        except BaseException:
            await connection.close()
            raise

    # Keep the original file URL for the existing certificate's file binding.
    engine = create_async_engine(make_url(database_url).set(drivername='sqlite+aiosqlite'),
                                 async_creator=connect, poolclass=NullPool)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await session.execute(text('BEGIN'))
            yield session
    finally:
        await engine.dispose()
