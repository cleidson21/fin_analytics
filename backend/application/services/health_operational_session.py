"""Finite, application-local authorization for the existing Health consumer."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from backend.application.services.local_ledger_scope import (
    HEALTH_GOAL_BUDGET_READ, LedgerCertificate, database_identity, read_certificate,
)
from backend.core.config import settings
from backend.database.url import sync_database_url


@dataclass
class HealthOperationalSession:
    database_url: URL
    certificate: LedgerCertificate
    expires_at: datetime
    monotonic_deadline: float
    session_id: str = field(default_factory=lambda: str(uuid4()))
    closed: bool = False

    @classmethod
    def authorize(cls, database_url, *, operator_authorized: bool, minutes: int = 15):
        """Called only by the explicit local operator, never from environment alone."""
        if operator_authorized is not True or type(minutes) is not int or not 1 <= minutes <= 15:
            raise RuntimeError('Explicit finite Health session authorization required')
        if (settings.ENVIRONMENT != 'development' or not settings.LOCAL_LEDGER_ENABLED
                or not settings.PLANNING_HEALTH_READ_ONLY_ENABLED
                or settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED or sqlite3.sqlite_version != '3.54.1'):
            raise RuntimeError('Temporary Health session prerequisites unavailable')
        certificate = read_certificate(HEALTH_GOAL_BUDGET_READ)
        now = datetime.now(timezone.utc)
        expires = min(now + timedelta(minutes=minutes), certificate.expires_at)
        result = cls(sync_database_url(database_url), certificate, expires,
                     time.monotonic() + (expires - now).total_seconds())
        result.validate(database_url)
        return result

    def close(self):
        self.closed = True

    def require_active(self):
        """Check the in-memory window without reading certificates or SQLite."""
        if (self.closed or datetime.now(timezone.utc) >= self.expires_at
                or time.monotonic() >= self.monotonic_deadline
                or settings.ENVIRONMENT != 'development'
                or not settings.LOCAL_LEDGER_ENABLED
                or not settings.PLANNING_HEALTH_READ_ONLY_ENABLED
                or settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED
                or sqlite3.sqlite_version != '3.54.1'):
            raise RuntimeError('Temporary Health session unavailable')

    def validate(self, database_url) -> Path:
        self.require_active()
        if sync_database_url(database_url) != self.database_url:
            raise RuntimeError('Health database binding mismatch')
        if read_certificate(HEALTH_GOAL_BUDGET_READ) != self.certificate:
            raise RuntimeError('Health certificate changed during the session')
        engine = create_engine(self.database_url)
        try:
            with Session(engine) as db:
                if database_identity(db) != self.certificate.database_identity:
                    raise RuntimeError('Health database binding mismatch')
        finally:
            engine.dispose()
        return Path(self.database_url.database).resolve(strict=True)
