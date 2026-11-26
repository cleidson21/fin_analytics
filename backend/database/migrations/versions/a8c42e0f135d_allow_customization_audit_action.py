"""Admit customization events in the existing Pierre audit action CHECK."""

import re

from alembic import op


revision = "a8c42e0f135d"
down_revision = "19ae237d6c44"
branch_labels = None
depends_on = None

_TABLE = "governance_audit_log"
_TEMP = "_fin02_governance_audit_log"
_CUSTOMIZATION = "UPDATE_CUSTOMIZATION"
_CHECK = re.compile(
    r"(?i:CHECK)\s*\(\s*(?i:action\s+IN)\s*\(\s*"
    r"'CREATE_CLASSIFICATION'\s*,\s*'UPDATE_CLASSIFICATION'\s*,\s*'ROLLBACK'"
    r"(?P<customization>\s*,\s*'UPDATE_CUSTOMIZATION')?(?P<close>\s*\)\s*\))"
)


def _rebuild(*, adding: bool) -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise RuntimeError("The Pierre audit repair requires SQLite")
    execute = bind.exec_driver_sql
    if not bind.connection.driver_connection.in_transaction:
        execute("PRAGMA foreign_keys=ON")
        execute("BEGIN IMMEDIATE")
    if execute("PRAGMA foreign_keys").scalar_one() != 1:
        raise RuntimeError("The Pierre audit repair requires enforced foreign keys")

    original = execute(
        "SELECT sql FROM sqlite_schema WHERE type='table' AND name=?", (_TABLE,)
    ).scalar_one()
    body = original[original.index("("):]
    matches = list(_CHECK.finditer(body))
    if len(matches) != 1 or bool(matches[0]["customization"]) == adding:
        raise RuntimeError("Unexpected Pierre audit action CHECK")
    match = matches[0]
    if adding:
        boundary = match.start("close")
        body = body[:boundary] + f", '{_CUSTOMIZATION}'" + body[boundary:]
    else:
        if execute(f"SELECT 1 FROM {_TABLE} WHERE action=? LIMIT 1", (_CUSTOMIZATION,)).first():
            raise RuntimeError("Downgrade would discard governed customization audit events")
        body = body[:match.start("customization")] + body[match.end("customization"):]

    if execute(
        "SELECT 1 FROM sqlite_schema WHERE name=? LIMIT 1", (_TEMP,)
    ).first():
        raise RuntimeError("Unexpected Pierre audit repair table")
    if execute("""
        SELECT s.name FROM sqlite_schema AS s, pragma_foreign_key_list(s.name) AS fk
        WHERE s.type='table' AND lower(fk.[table])=?
    """, (_TABLE,)).first():
        raise RuntimeError("Cannot rebuild Pierre audit with inbound foreign keys")
    columns = execute(f"PRAGMA table_xinfo('{_TABLE}')").mappings().all()
    if any(column["hidden"] for column in columns):
        raise RuntimeError("Cannot rebuild Pierre audit with hidden or generated columns")
    projection = ", ".join('"' + column["name"].replace('"', '""') + '"' for column in columns)
    attached = execute("""
        SELECT sql FROM sqlite_schema
        WHERE tbl_name=? AND type IN ('index', 'trigger') AND sql IS NOT NULL
        ORDER BY type, name
    """, (_TABLE,)).scalars().all()
    prior_sequence = None
    if execute("SELECT 1 FROM sqlite_schema WHERE name='sqlite_sequence'").first():
        prior_sequence = execute("SELECT seq FROM sqlite_sequence WHERE name=?", (_TABLE,)).scalar_one_or_none()

    rename_mode = execute("PRAGMA legacy_alter_table").scalar_one()
    execute("PRAGMA legacy_alter_table=ON")
    try:
        execute(f"CREATE TABLE {_TEMP} {body}")
        execute(f"INSERT INTO {_TEMP} ({projection}) SELECT {projection} FROM {_TABLE}")
        execute(f"DROP TABLE {_TABLE}")
        execute(f"ALTER TABLE {_TEMP} RENAME TO {_TABLE}")
        for sql in attached:
            execute(sql)
        if prior_sequence is not None:
            # Keep IDs monotonic even when previous deletions left gaps above max(id).
            execute("DELETE FROM sqlite_sequence WHERE name=?", (_TABLE,))
            execute("INSERT INTO sqlite_sequence(name, seq) VALUES (?, ?)", (_TABLE, prior_sequence))
        if execute(f"PRAGMA foreign_key_check('{_TABLE}')").first():
            raise RuntimeError("The repaired Pierre audit violates foreign keys")
    finally:
        execute(f"PRAGMA legacy_alter_table={int(rename_mode)}")


def upgrade():
    _rebuild(adding=True)


def downgrade():
    _rebuild(adding=False)
