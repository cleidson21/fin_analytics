from importlib import import_module

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
import sqlalchemy as sa

from backend.core.config import settings
from backend.domains.pierre.models import GovernanceAuditLog


PREVIOUS = "6fd2e1b4a9c7"
FIN02 = "19ae237d6c44"


@pytest.fixture
def previous_ledger(tmp_path, monkeypatch):
    path = tmp_path / "fin02-migration.db"
    url = f"sqlite:///{path.as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    engine = sa.create_engine(url)

    @sa.event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as connection:
        initial = import_module("backend.database.migrations.versions.8a1fe46d6dcc_initial_pierre_schema")
        with Operations.context(MigrationContext.configure(connection)):
            initial.upgrade()
        # The accepted ledger's governance schema predates its Alembic bookkeeping.
        for definition in ("governance_status VARCHAR NOT NULL DEFAULT 'PENDING'", "economic_classification VARCHAR",
                           "notes VARCHAR", "investment_name VARCHAR", "governed_at DATETIME",
                           "opaque_legacy_column TEXT CHECK (opaque_legacy_column != '')"):
            connection.exec_driver_sql(f"ALTER TABLE transactions ADD COLUMN {definition}")
        GovernanceAuditLog.__table__.create(connection)
        connection.exec_driver_sql("INSERT INTO accounts(provider, external_id, name, type) VALUES('pierre','a','Conta','BANK')")
        connection.exec_driver_sql("INSERT INTO categories VALUES('pierre','Alimentação','alimentacao')")
        connection.exec_driver_sql("""
            INSERT INTO transactions(provider, external_id, account_provider, account_external_id, description,
                category, amount, currency, date, status, type, manual_transaction, governance_status,
                economic_classification, notes, investment_name, opaque_legacy_column)
            VALUES('pierre','t','pierre','a','Original','Outros',150.50,'BRL','2026-01-23','POSTED','DEBIT',0,
                'CLASSIFIED','SAIDA','Anterior','Investimento','extra')
        """)
        connection.exec_driver_sql("""INSERT INTO governance_audit_log
            (provider, external_id, action, changed_at) VALUES('pierre','t','CREATE_CLASSIFICATION','2026-01-23')""")
        connection.exec_driver_sql("CREATE INDEX historical_tx_idx ON transactions (substr(description, 1, 3)) WHERE amount > 0")
        connection.exec_driver_sql("CREATE TABLE preserved_trigger_log (description TEXT)")
        connection.exec_driver_sql("""CREATE TRIGGER prior_tx_trigger AFTER UPDATE OF description ON transactions
            BEGIN INSERT INTO preserved_trigger_log VALUES (new.description); END""")
        connection.exec_driver_sql("CREATE VIEW prior_tx_view AS SELECT provider, external_id FROM transactions")
        connection.exec_driver_sql("CREATE TABLE historical_evidence (snapshot TEXT NOT NULL)")
        connection.exec_driver_sql("INSERT INTO historical_evidence VALUES ('published fixture')")
    config = Config("alembic.ini")
    command.stamp(config, PREVIOUS)
    yield engine, config
    engine.dispose()


def _attributes(connection):
    return connection.exec_driver_sql("""SELECT provider, external_id, account_provider, account_external_id,
        description, category, amount, currency, date, status, type, manual_transaction, governance_status,
        economic_classification, notes, investment_name, opaque_legacy_column FROM transactions""").one()


def test_fin02_upgrade_preserves_existing_structure_and_pristine_downgrade(previous_ledger):
    engine, config = previous_ledger
    with engine.connect() as connection:
        before = _attributes(connection)
        audit = connection.exec_driver_sql("SELECT * FROM governance_audit_log").all()
        attached = connection.exec_driver_sql("SELECT sql FROM sqlite_schema WHERE name LIKE 'prior_%' OR name='historical_tx_idx' ORDER BY name").all()
    command.upgrade(config, FIN02)
    with engine.begin() as connection:
        assert _attributes(connection) == before
        assert connection.exec_driver_sql("SELECT * FROM governance_audit_log").all() == audit
        assert connection.exec_driver_sql("SELECT sql FROM sqlite_schema WHERE name LIKE 'prior_%' OR name='historical_tx_idx' ORDER BY name").all() == attached
        assert connection.exec_driver_sql("SELECT * FROM prior_tx_view").one() == ("pierre", "t")
        assert connection.exec_driver_sql("SELECT snapshot FROM historical_evidence").scalar_one() == "published fixture"
        assert connection.exec_driver_sql("SELECT custom_description,custom_category_provider,custom_category_name,customization_revision FROM transactions").one() == (None, None, None, 0)
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        for invalid in ("custom_category_provider='pierre'", "customization_revision=0.5",
                        "custom_category_provider='pierre', custom_category_name='Inexistente'",
                        "account_external_id='unknown'", "opaque_legacy_column=''"):
            with pytest.raises(sa.exc.IntegrityError):
                connection.exec_driver_sql(f"UPDATE transactions SET {invalid}")
        connection.exec_driver_sql("UPDATE transactions SET description=description")
        assert connection.exec_driver_sql("SELECT * FROM preserved_trigger_log").one() == ("Original",)
    command.downgrade(config, PREVIOUS)
    with engine.connect() as connection:
        assert _attributes(connection) == before
        assert connection.exec_driver_sql("SELECT * FROM governance_audit_log").all() == audit
        assert connection.exec_driver_sql("SELECT sql FROM sqlite_schema WHERE name LIKE 'prior_%' OR name='historical_tx_idx' ORDER BY name").all() == attached
        assert 'customization_revision' not in {item[1] for item in connection.exec_driver_sql("PRAGMA table_info('transactions')")}


def test_fin02_downgrade_refuses_to_discard_customization(previous_ledger):
    engine, config = previous_ledger
    command.upgrade(config, FIN02)
    with engine.begin() as connection:
        connection.exec_driver_sql("UPDATE transactions SET custom_category_provider='pierre', custom_category_name='Alimentação', customization_revision=1")
        with pytest.raises(sa.exc.IntegrityError):
            connection.exec_driver_sql("DELETE FROM categories")
    with pytest.raises(RuntimeError, match="discard governed customization"):
        command.downgrade(config, PREVIOUS)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == FIN02
        assert connection.exec_driver_sql("SELECT custom_category_name FROM transactions").scalar_one() == "Alimentação"


def test_fin02_refuses_unverified_inbound_references_before_changes(previous_ledger):
    engine, config = previous_ledger
    with engine.begin() as connection:
        connection.exec_driver_sql("""CREATE TABLE inbound_attachment(p TEXT, t TEXT,
            FOREIGN KEY(p,t) REFERENCES transactions(provider, external_id) ON DELETE CASCADE)""")
        connection.exec_driver_sql("INSERT INTO inbound_attachment VALUES('pierre','t')")
    with pytest.raises(RuntimeError, match="inbound foreign keys"):
        command.upgrade(config, FIN02)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == PREVIOUS
        assert connection.exec_driver_sql("SELECT * FROM inbound_attachment").one() == ("pierre", "t")


def test_fin02_failure_during_rebuild_restores_prior_table_and_revision(previous_ledger):
    engine, config = previous_ledger
    with engine.connect() as connection:
        before = _attributes(connection)
        schema = connection.exec_driver_sql("SELECT * FROM sqlite_schema ORDER BY name").all()

    def break_rename(_connection, _cursor, stmt, *_args):
        if stmt == "ALTER TABLE _fin02_transactions RENAME TO transactions":
            raise RuntimeError("Synthetic rebuild failure")

    sa.event.listen(sa.Engine, "before_cursor_execute", break_rename)
    try:
        with pytest.raises(RuntimeError, match="Synthetic rebuild failure"):
            command.upgrade(config, FIN02)
    finally:
        sa.event.remove(sa.Engine, "before_cursor_execute", break_rename)
    with engine.connect() as connection:
        assert _attributes(connection) == before
        assert connection.exec_driver_sql("SELECT * FROM sqlite_schema ORDER BY name").all() == schema
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == PREVIOUS
