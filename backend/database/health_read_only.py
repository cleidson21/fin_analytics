"""Request-local disposable SQLite reader; WAL requires existing sidecars.

Read-only SQL is not a guarantee of immutable SHM bytes. No operational authority.
"""
from contextlib import asynccontextmanager
from pathlib import Path
import sqlite3

import aiosqlite
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.database.disposable import require_disposable_sqlite_path, require_disposable_sqlite_url


def _read_file_identity(path: Path) -> tuple:
    # Inspect only verified disposable files. Never let SQLite create missing WAL
    # sidecars as a fallback. Checks are defensive, not an atomic filesystem lock.
    if Path(str(path) + '-journal').exists():
        raise RuntimeError('Read-only Health refuses recovery journals')
    with path.open('rb') as source:
        header = source.read(20)
    if header[:16] != b'SQLite format 3\x00' or header[18:20] not in (b'\x01\x01', b'\x02\x02'):
        raise RuntimeError('Unsupported read-only SQLite journal state')
    metadata = path.stat()
    identity = (metadata.st_dev, metadata.st_ino, header[18:20])
    if header[18:20] == b'\x01\x01':
        if any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm')):
            raise RuntimeError('Unexpected sidecars for rollback-journal database')
        return identity
    for suffix, minimum in (('-wal', 32), ('-shm', 32768)):
        sidecar = require_disposable_sqlite_path(str(path) + suffix, allow_memory=False)
        with sidecar.open('rb') as source:
            prefix = source.read(4)
        info = sidecar.stat()
        if info.st_size < minimum or (suffix == '-wal' and prefix not in (b'7\x7f\x06\x82', b'7\x7f\x06\x83')):
            raise RuntimeError('Invalid read-only WAL sidecar')
        identity += (info.st_dev, info.st_ino)
    return identity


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

    Trusted filesystem and stable journal/sidecar identities are prerequisites.
    WAL readers may update shared-memory bookkeeping, but cannot write SQL data.
    Pre/post checks are not an atomic filesystem/SQLite open lock. Missing sidecars
    are refused; checkpoint/truncation can cause a controlled, non-retried failure.
    Operational paths remain prohibited by the disposable-root boundary.
    """
    path = require_disposable_sqlite_url(database_url, allow_memory=False)
    identity = _read_file_identity(path)

    async def connect():
        checked = require_disposable_sqlite_url(database_url, allow_memory=False)
        if checked != path or _read_file_identity(path) != identity:
            raise RuntimeError('Read-only database identity changed')
        connection = await aiosqlite.connect(path.as_uri() + '?mode=ro', uri=True)
        try:
            if _read_file_identity(path) != identity:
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
