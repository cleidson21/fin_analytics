"""Add governed description and category preferences to the Pierre ledger."""

from alembic import op


revision = "19ae237d6c44"
down_revision = "6fd2e1b4a9c7"
branch_labels = None
depends_on = None

_INDEX = "ix_transactions_custom_category"
_TEMP = "_fin02_transactions"
_COLUMNS = {"custom_description", "custom_category_provider", "custom_category_name", "customization_revision"}
_ADDED_COLUMNS = """
    custom_description VARCHAR(200),
    custom_category_provider VARCHAR,
    custom_category_name VARCHAR,
    customization_revision INTEGER DEFAULT '0' NOT NULL,
"""
_ADDED_CONSTRAINTS = """,
    CONSTRAINT ck_transactions_custom_category_pair
        CHECK ((custom_category_provider IS NULL) = (custom_category_name IS NULL)),
    CONSTRAINT ck_transactions_customization_revision
        CHECK (typeof(customization_revision) = 'integer' AND customization_revision >= 0),
    CONSTRAINT fk_transactions_custom_category FOREIGN KEY (custom_category_provider, custom_category_name)
        REFERENCES categories (provider, name) ON DELETE RESTRICT ON UPDATE RESTRICT
"""


def _quote(identifier):
    return '"' + identifier.replace('"', '""') + '"'


def _rebuild(*, adding):
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise RuntimeError("FIN-02 migration requires the SQLite Pierre ledger")
    execute = bind.exec_driver_sql
    execute("PRAGMA foreign_keys=ON")
    if not execute("PRAGMA foreign_keys").scalar():
        raise RuntimeError("FIN-02 requires enforced SQLite foreign keys")
    # Python's legacy SQLite driver does not begin a transaction on DDL.
    if not bind.connection.driver_connection.in_transaction:
        execute("BEGIN IMMEDIATE")

    tables = set(execute("SELECT name FROM sqlite_schema WHERE type='table'").scalars())
    if not {"transactions", "categories", "governance_audit_log"} <= tables or _TEMP in tables:
        raise RuntimeError("FIN-02 requires the existing governed Pierre schema")
    inbound = execute("""
        SELECT s.name FROM sqlite_schema AS s, pragma_foreign_key_list(s.name) AS fk
        WHERE s.type='table' AND lower(fk.[table])='transactions'
    """).first()
    if inbound:
        raise RuntimeError("FIN-02 cannot rebuild transactions with inbound foreign keys")

    original = execute("SELECT sql FROM sqlite_schema WHERE type='table' AND name='transactions'").scalar_one()
    columns = execute("PRAGMA table_xinfo('transactions')").mappings().all()
    names = {column['name'] for column in columns}
    if not {"governance_status", "economic_classification", "notes", "investment_name", "governed_at"} <= names:
        raise RuntimeError("FIN-02 requires existing transaction governance columns")
    if any(column['hidden'] for column in columns):
        raise RuntimeError("FIN-02 does not rebuild generated or hidden transaction columns")
    if (adding and names & _COLUMNS) or (not adding and not _COLUMNS <= names):
        raise RuntimeError("Unexpected FIN-02 transaction columns")

    # Preserve the original CREATE body verbatim (types, defaults, PK, checks,
    # collations, table options). Replay explicit indexes and triggers afterward.
    body = original[original.index('('):]
    if adding:
        head, close, tail = body.rpartition(')')
        body = '(' + _ADDED_COLUMNS + head[1:] + _ADDED_CONSTRAINTS + close + tail
    else:
        if execute("SELECT 1 FROM transactions WHERE customization_revision <> 0 OR custom_description IS NOT NULL "
                   "OR custom_category_provider IS NOT NULL LIMIT 1").first():
            raise RuntimeError("Downgrade would discard governed customization; revert the application instead")
        if not body.startswith('(' + _ADDED_COLUMNS) or body.count(_ADDED_CONSTRAINTS) != 1:
            raise RuntimeError("Unexpected FIN-02 schema shape for downgrade")
        body = '(' + body[1 + len(_ADDED_COLUMNS):].replace(_ADDED_CONSTRAINTS, '', 1)

    attached = execute("""
        SELECT sql FROM sqlite_schema
        WHERE tbl_name='transactions' AND type IN ('index', 'trigger') AND sql IS NOT NULL AND name <> ?
        ORDER BY type, name
    """, (_INDEX,)).scalars().all()
    copied_names = [column['name'] for column in columns if column['name'] not in _COLUMNS]
    projection = ', '.join(map(_quote, copied_names))
    rename_mode = execute("PRAGMA legacy_alter_table").scalar_one()
    # Keep views and external trigger bodies pointing to the original table name.
    execute("PRAGMA legacy_alter_table=ON")
    try:
        execute(f'CREATE TABLE {_TEMP} {body}')
        execute(f'INSERT INTO {_TEMP} ({projection}) SELECT {projection} FROM transactions')
        execute('DROP TABLE transactions')
        execute(f'ALTER TABLE {_TEMP} RENAME TO transactions')
        for sql in attached:
            execute(sql)
        if adding:
            execute(f'CREATE INDEX {_INDEX} ON transactions (custom_category_provider, custom_category_name)')
        if execute("PRAGMA foreign_key_check('transactions')").first():
            raise RuntimeError("FIN-02 transaction foreign key integrity check failed")
    finally:
        execute(f"PRAGMA legacy_alter_table={int(rename_mode)}")


def upgrade():
    _rebuild(adding=True)


def downgrade():
    _rebuild(adding=False)
