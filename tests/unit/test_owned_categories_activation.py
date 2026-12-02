"""CAT lifecycle invariants over the official Alembic chain, in disposable SQLite."""
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import sqlalchemy as sa
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.domain.enums.user_role import UserRole
from backend.domains.pierre.models import Account, Category, Transaction
from backend.domains.pierre.owned_categories import owned_labels
from backend.infrastructure.persistence.models.sync_log import SyncLogModel
from backend.infrastructure.persistence.models.user import UserModel


def test_rename_and_archive_preserve_transaction_and_budget_identity(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'owned.db').as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    engine = sa.create_engine(url)
    SyncLogModel.__table__.create(engine)
    config = Config("alembic.ini")
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    legacy = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(legacy)
    command.upgrade(config, "21b6d8a0e4c9")

    owner, key = uuid4(), "own_" + uuid4().hex
    with Session(engine) as db:
        db.add(UserModel(id=owner, name="Synthetic", email="category@example.test",
                         hashed_password="unused", is_active=True, is_verified=True,
                         role=UserRole.VIEWER, created_at=datetime(2026, 12, 1, tzinfo=timezone.utc)))
        db.add(Account(provider="test", external_id="account", name="Synthetic", type="CHECKING"))
        db.add(Category(provider="finanalytics", name=key, normalized_name=None))
        db.flush()
        db.execute(sa.text("INSERT INTO owned_categories(user_id,category_name,display_name,normalized_name,archived,revision) "
                           "VALUES (:owner,:key,'Mercado','mercado',0,1)"), {"owner": owner.hex, "key": key})
        db.add(Transaction(provider="test", external_id="tx", account_provider="test",
                           account_external_id="account", description="Synthetic expense",
                           amount=Decimal("-10.00"), currency="BRL",
                           date=datetime(2026, 11, 1), status="POSTED", type="CARD",
                           governance_status="CLASSIFIED", economic_classification="SAIDA",
                           category="Source", custom_category_provider="finanalytics",
                           custom_category_name=key))
        db.execute(sa.text("INSERT INTO monthly_category_budgets(user_id,month,category_provider,category_name,limit_brl,revision) "
                           "VALUES (:owner,'2026-11','finanalytics',:key,'100.00',1)"),
                   {"owner": owner.hex, "key": key})
        db.commit()
        db.info["owned_category_labels"] = owned_labels(db, owner)
        tx = db.query(Transaction).filter_by(external_id="tx").one()
        assert tx.effective_category == "Mercado"
        db.execute(sa.text("UPDATE owned_categories SET display_name='Compras',normalized_name='compras',revision=2 "
                           "WHERE user_id=:owner AND category_name=:key"), {"owner": owner.hex, "key": key})
        db.commit()
        db.info["owned_category_labels"] = owned_labels(db, owner)
        db.expire_all()
        tx = db.query(Transaction).filter_by(external_id="tx").one()
        assert tx.effective_category == "Compras"
        assert (tx.custom_category_provider, tx.custom_category_name) == ("finanalytics", key)
        assert db.execute(sa.text("SELECT category_name,limit_brl FROM monthly_category_budgets "
                                  "WHERE user_id=:owner"), {"owner": owner.hex}).one() == (key, "100.00")
        db.execute(sa.text("UPDATE owned_categories SET archived=1,revision=3 WHERE user_id=:owner AND category_name=:key"),
                   {"owner": owner.hex, "key": key})
        db.commit()
        db.info["owned_category_labels"] = owned_labels(db, owner)
        assert bool(db.info["owned_category_labels"][key]["archived"]) is True
        assert tx.effective_category == "Compras"
        assert db.execute(sa.text("PRAGMA foreign_key_check")).fetchall() == []
    engine.dispose()
