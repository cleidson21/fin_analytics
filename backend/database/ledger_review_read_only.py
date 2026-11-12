"""Request-local metadata-only reader for the existing offline V1 operator."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.application.services.local_ledger_scope import LedgerScopeDenied, database_identity, DENIED
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.database.health_read_only import _authorize_read
from backend.database.url import sync_database_url
from backend.infrastructure.persistence.models.user import UserModel


INVENTORY_COLUMNS = {
    'users': {'id', 'is_active'},
    'accounts': {'provider', 'external_id', 'name'},
    'transactions': {'provider', 'external_id', 'account_provider', 'account_external_id'},
    'categories': {'provider', 'name'},
    'governance_audit_log': {'id', 'provider', 'external_id'},
}


def authorize_inventory(action, first, second, database, trigger):
    if _authorize_read(action, first, second, database, trigger) != sqlite3.SQLITE_OK:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ:
        permitted = database == 'main' and second in INVENTORY_COLUMNS.get(first, set())
        return sqlite3.SQLITE_OK if permitted else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA:
        permitted = first in {'query_only', 'read_uncommitted'} and second is None
        return sqlite3.SQLITE_OK if permitted else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def file_identity(path):
    if Path(str(path) + '-journal').exists():
        raise RuntimeError('Review reader refuses recovery journals')
    with path.open('rb') as stream:
        header = stream.read(20)
    if header[:16] != b'SQLite format 3\0' or header[18:20] not in (b'\1\1', b'\2\2'):
        raise RuntimeError('Unsupported review database header')
    files = [path]
    if header[18:20] == b'\2\2':
        files += [Path(str(path) + '-wal'), Path(str(path) + '-shm')]
        if files[1].stat().st_size < 32 or files[2].stat().st_size < 32768:
            raise RuntimeError('Existing WAL/SHM required')
        with files[1].open('rb') as stream:
            if stream.read(4) not in (b'7\x7f\6\x82', b'7\x7f\6\x83'):
                raise RuntimeError('Invalid WAL header')
    elif any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm')):
        raise RuntimeError('Unexpected review database sidecars')
    return tuple((p.stat().st_dev, p.stat().st_ino) for p in files)


@contextmanager
def ledger_review_session(database_url, *, certificate=None):
    """Keep the V1 URL/file binding and one consistent snapshot through close.

    The Health operator supplies its verified existing certificate. The legacy
    first-review operator can bootstrap a pending draft before certification.
    Issuance authorization is enforced separately by the V1 issuer.
    WAL bookkeeping follows Policy B. This reader cannot activate Health.
    """
    url = sync_database_url(database_url)
    path = Path(url.database).resolve(strict=True)
    identity = file_identity(path)
    native = []

    def connect():
        if file_identity(path) != identity:
            raise RuntimeError('Review database identity changed')
        connection = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, isolation_level=None)
        try:
            if file_identity(path) != identity:
                raise RuntimeError('Review database identity changed during open')
            connection.execute('PRAGMA query_only=ON')
            connection.set_authorizer(authorize_inventory)
            native.append(connection)
            return connection
        except BaseException:
            connection.close()
            raise

    engine = create_engine(url, creator=connect, poolclass=NullPool)
    try:
        with Session(engine) as db:
            if certificate is not None and database_identity(db) != certificate.database_identity:
                raise LedgerScopeDenied(DENIED)
            db.execute(text('BEGIN'))
            if db.execute(text('PRAGMA query_only')).scalar_one() != 1:
                raise RuntimeError('Review query_only is missing')
            if certificate is not None:
                owner = SingleTenantUserScopeGuard().resolve(db, certificate.user_id)
                active = db.execute(select(UserModel.is_active).where(UserModel.id == owner.user_id)).scalar_one()
                if not active:
                    raise LedgerScopeDenied(DENIED)
            yield db
            if native[0].total_changes or not native[0].in_transaction:
                raise RuntimeError('Review read snapshot invariant failed')
            if file_identity(path) != identity:
                raise RuntimeError('Review database identity changed during inspection')
            if certificate is not None and database_identity(db) != certificate.database_identity:
                raise LedgerScopeDenied(DENIED)
    finally:
        engine.dispose()
