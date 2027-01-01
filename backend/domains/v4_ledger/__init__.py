"""FinAnalytics V4 — Provider-Agnostic Financial Core (V4-01).

Single canonical ORM on `backend.database.base.Base` replacing the dual V3
`LegacyBase` / `Base` split. Clean SQLite bootstrap from an empty database
with an explicit fail-closed guard against accidental execution on V3 databases.
"""
from __future__ import annotations

from backend.domains.v4_ledger.schema import (
    V4_BASELINE_VERSION,
    V4SchemaGuardError,
    assert_not_v3_database,
    ensure_v4_schema_ready,
    init_v4_database,
    seed_canonical_taxonomy,
)

__all__ = [
    "V4_BASELINE_VERSION",
    "V4SchemaGuardError",
    "assert_not_v3_database",
    "ensure_v4_schema_ready",
    "init_v4_database",
    "seed_canonical_taxonomy",
]
