import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4
from types import SimpleNamespace

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from fastapi import Depends, HTTPException
import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.api.dependencies.database import get_db_session
from backend.core.config import settings
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.watchlist_tables import watchlist_entries
from backend.infrastructure.security.jwt_service import JWTService
from backend.infrastructure.security.password_hasher import PasswordHasher
from backend.main import app


PREVIOUS = "8f6fa1b2c49e"
REVISION = "4da15f80c7e2"
RESOURCE = "/api/v1/watchlist"
SECRET = "watchlist-synthetic-secret-httptests"


def upgrade_to_previous(config, engine):
    # The pre-merge Core and Pierre migrations both create three table names.
    # Reproduce the accepted hybrid layout with Pierre owning those tables.
    SyncLogModel.__table__.create(engine)
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    legacy = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(legacy)
    command.upgrade(config, PREVIOUS)


@pytest.fixture
def watchlist_db(tmp_path, monkeypatch):
    path = (tmp_path / "watchlist.db").as_posix()
    url = f"sqlite:///{path}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    monkeypatch.setattr(settings, "JWT_SECRET", SECRET)
    config = Config("alembic.ini")
    ids = [uuid4(), uuid4()]
    engine = sa.create_engine(url)
    upgrade_to_previous(config, engine)
    engine.dispose()

    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    sa.event.listen(engine, "connect", foreign_keys)
    with engine.begin() as connection:
        connection.execute(sa.insert(UserModel.__table__), [
            dict(id=user_id, name="Synthetic", email=f"watchlist-{i}@example.test",
                 hashed_password="unused", is_active=True, is_verified=True, role=UserRole.VIEWER,
                 created_at=datetime(2026, 11, 26, tzinfo=timezone.utc))
            for i, user_id in enumerate(ids)
        ])

    async_engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
    sa.event.listen(async_engine.sync_engine, "connect", foreign_keys)
    factory = async_sessionmaker(async_engine, expire_on_commit=False)

    async def session():
        async with factory() as db:
            try:
                yield db
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    monkeypatch.setattr(app, "dependency_overrides", {get_db_session: session})
    issuer = JWTService(SECRET, 60, 7)

    def headers(i):
        return {"Authorization": f"Bearer {issuer.create_access_token(str(ids[i]))}"}

    yield config, engine, ids, headers
    engine.dispose()
    asyncio.run(async_engine.dispose())


def test_previous_schema_and_additive_alembic_migration(watchlist_db):
    config, engine, ids, headers = watchlist_db
    with TestClient(app) as client:
        assert client.get(RESOURCE).status_code == 401
        pending = client.get(RESOURCE, headers=headers(0))
        assert pending.status_code == 503
        assert pending.json() == {"detail": {"code": "WATCHLIST_SCHEMA_PENDING"}}
        assert client.put(RESOURCE, headers=headers(0), json={"market": "B3", "symbol": "TEST3"}).status_code == 503

    command.upgrade(config, REVISION)
    with engine.begin() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == REVISION
        assert connection.execute(sa.select(sa.func.count()).select_from(UserModel.__table__)).scalar_one() == len(ids)
        for values in (
            {"user_id": uuid4(), "market": "B3", "symbol": "TEST3"},
            {"user_id": ids[0], "market": "B3", "symbol": "BAD/SYMBOL"},
            {"user_id": ids[0], "market": "UNKNOWN", "symbol": "TEST3"},
        ):
            with pytest.raises(sa.exc.IntegrityError):
                connection.execute(sa.insert(watchlist_entries).values(**values))
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    command.downgrade(config, PREVIOUS)
    assert not sa.inspect(engine).has_table("watchlist_entries")
    command.upgrade(config, REVISION)
    assert sa.inspect(engine).has_table("watchlist_entries")


def test_owned_list_concurrent_idempotent_writes_and_new_sessions(watchlist_db):
    config, engine, ids, headers = watchlist_db
    command.upgrade(config, REVISION)
    path_b3 = f"{RESOURCE}/B3/TEST3"
    b3 = {"market": "B3", "symbol": "TEST3"}
    nyse = {"market": "NYSE", "symbol": "TEST3"}
    with TestClient(app) as client:
        openapi = client.get("/openapi.json").json()["paths"]
        assert set(openapi[RESOURCE]) == {"get", "put"}
        assert all(openapi[RESOURCE][verb]["security"] for verb in ("get", "put"))
        assert openapi[f"{RESOURCE}/{{market}}/{{symbol}}"]["delete"]["security"]
        assert client.put(RESOURCE, json=b3).status_code == 401
        assert client.delete(path_b3).status_code == 401
        assert client.put(RESOURCE, headers=headers(0), json={**b3, "user_id": str(ids[1])}).status_code == 422
        assert client.put(RESOURCE, headers=headers(0), json={**b3, "symbol": "test3"}).status_code == 422
        authorization = headers(0)
        with ThreadPoolExecutor(max_workers=6) as pool:
            statuses = list(pool.map(
                lambda _: client.put(RESOURCE, headers=authorization, json=b3).status_code,
                range(12),
            ))
        assert statuses == [204] * 12
        assert client.put(RESOURCE, headers=headers(0), json=nyse).status_code == 204
        assert client.get(RESOURCE, headers=headers(1)).json() == []
        assert client.delete(path_b3, headers=headers(1)).status_code == 204
        assert client.put(RESOURCE, headers=headers(1), json=b3).status_code == 204

    with TestClient(app) as restarted:
        assert restarted.get(RESOURCE, headers=headers(0)).json() == [b3, nyse]
        assert restarted.get(RESOURCE, headers=headers(1)).json() == [b3]
        assert restarted.delete(path_b3, headers=headers(0)).status_code == 204
        assert restarted.delete(path_b3, headers=headers(0)).status_code == 204
        assert restarted.get(RESOURCE, headers=headers(0)).json() == [nyse]
        assert restarted.get(RESOURCE, headers=headers(1)).json() == [b3]
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM position_snapshots").scalar_one() == 0
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM assets").scalar_one() == 0


def test_password_change_revokes_old_and_legacy_tokens(watchlist_db):
    config, engine, ids, headers = watchlist_db
    command.upgrade(config, "29ba531c8e74")
    old_password = "synthetic-password-old"
    new_password = "synthetic-password-new"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).values(
            hashed_password=PasswordHasher().hash_password(old_password)
        ))
    def login(client, index, password):
        return client.post("/api/v1/auth/login", json={
            "email": f"watchlist-{index}@example.test", "password": password,
        })
    with TestClient(app, raise_server_exceptions=False) as client:
        first = login(client, 0, old_password)
        second = login(client, 1, old_password)
        assert first.status_code == second.status_code == 200
        old_access = first.json()["access_token"]
        old_refresh = first.json()["refresh_token"]
        other_access = second.json()["access_token"]
        old_headers = {"Authorization": f"Bearer {old_access}"}
        assert client.get(RESOURCE, headers=old_headers).status_code == 200
        legacy_headers = headers(0)
        assert client.get(RESOURCE, headers=legacy_headers).status_code == 401
        endpoint = "/api/v1/auth/password-change"
        body = dict(current_password="wrong-password", new_password=new_password, confirmation=new_password)
        assert client.post(endpoint, headers=old_headers, json=body).status_code == 400
        body["current_password"] = old_password
        body["new_password"] = "short"
        body["confirmation"] = "short"
        assert client.post(endpoint, headers=old_headers, json=body).status_code == 422
        body["new_password"] = body["confirmation"] = new_password
        assert client.post(endpoint, headers=old_headers, json=body).status_code == 204
        assert client.get(RESOURCE, headers=old_headers).status_code == 401
        assert client.get(RESOURCE, headers=legacy_headers).status_code == 401
        assert client.get(RESOURCE, headers={"Authorization": f"Bearer {old_refresh}"}).status_code == 401
        assert client.get(RESOURCE, headers={"Authorization": f"Bearer {other_access}"}).status_code == 200
        assert login(client, 0, old_password).status_code == 401
        new_login = login(client, 0, new_password)
        assert new_login.status_code == 200
        assert client.get(RESOURCE, headers={"Authorization": f"Bearer {new_login.json()['access_token']}"}).status_code == 200
        for response in (first, second, new_login):
            assert old_password not in response.text and new_password not in response.text
    with engine.connect() as connection:
        event = connection.exec_driver_sql("SELECT event, user_id FROM security_events").one()
        assert event == ("PASSWORD_CHANGED", ids[0].hex)
        assert connection.exec_driver_sql("SELECT version FROM security_session_versions WHERE user_id=?", (ids[0].hex,)).scalar_one() == 1


def test_monthly_budget_uses_governed_expenses_and_revision(watchlist_db):
    from backend.api.routers.monthly_budget import BudgetLimitRequest, monthly_budget, set_monthly_budget_limit

    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "63e2a147bf90")
    with engine.begin() as connection:
        connection.exec_driver_sql("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','a','Synthetic','BANK')")
        connection.exec_driver_sql("INSERT INTO categories(provider,name) VALUES('pierre','Mercado')")
        connection.exec_driver_sql("INSERT INTO categories(provider,name) VALUES('pierre','Casa')")
        for external_id, category, amount, classification in (
            ('one', 'Mercado', '60.00', 'SAIDA'),
            ('two', 'Casa', '25.00', 'SAIDA'),
            ('ignored', 'Mercado', '99.00', 'IGNORAR'),
        ):
            connection.exec_driver_sql(
                "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,description,"
                "category,amount,currency,date,status,type,manual_transaction,governance_status,economic_classification) "
                "VALUES('pierre',?,'pierre','a','Synthetic',?,?,'BRL','2026-11-05','POSTED','DEBIT',0,'CLASSIFIED',?)",
                (external_id, category, amount, classification),
            )
    with sa.orm.Session(engine) as db:
        scope = SimpleNamespace(db=db, certificate=SimpleNamespace(accounts=()), begin_write=lambda _: None)
        owner = SimpleNamespace(id=ids[0])
        other = SimpleNamespace(id=ids[1])
        before = monthly_budget("2026-11", owner, scope)
        assert before["planned_brl"] is None
        assert before["realized_brl"] == "85.00"
        assert all(row["limit_brl"] is None for row in before["categories"])
        request = BudgetLimitRequest(month="2026-11", category_provider="pierre", category_name="Mercado",
                                     limit_brl="50.00", expected_revision=0)
        assert set_monthly_budget_limit(request, owner, scope)["revision"] == 1
        own = monthly_budget("2026-11", owner, scope)
        assert own["planned_brl"] == "50.00"
        mercado = next(row for row in own["categories"] if row["category_name"] == "Mercado")
        assert mercado["realized_brl"] == "60.00"
        assert mercado["exceeded_brl"] == "10.00"
        assert mercado["used_percent"] == "120.00"
        assert monthly_budget("2026-11", other, scope)["planned_brl"] is None
        request.limit_brl = "0.00"
        request.expected_revision = 1
        assert set_monthly_budget_limit(request, owner, scope)["revision"] == 2
        zero = next(row for row in monthly_budget("2026-11", owner, scope)["categories"] if row["category_name"] == "Mercado")
        assert zero["limit_brl"] == "0.00" and zero["used_percent"] is None
        db.execute(sa.text("INSERT INTO categories(provider,name) VALUES('manual','Alimentos')"))
        db.execute(sa.text("UPDATE transactions SET custom_category_provider='manual', "
                           "custom_category_name='Alimentos' WHERE external_id='one'"))
        db.commit()
        recategorized = monthly_budget("2026-11", owner, scope)
        assert next(row for row in recategorized["categories"] if row["category_name"] == "Alimentos")["category_provider"] == "manual"
        assert next(row for row in recategorized["categories"] if row["category_name"] == "Mercado")["realized_brl"] is None
        db.execute(sa.text("INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                           "description,category,amount,currency,date,status,type,manual_transaction,"
                           "governance_status,economic_classification) VALUES('pierre','uncovered','pierre','a',"
                           "'Synthetic','Casa','7.00','USD','2026-11-06','POSTED','DEBIT',0,'CLASSIFIED','SAIDA')"))
        db.commit()
        uncovered = monthly_budget("2026-11", owner, scope)
        assert uncovered["realized_brl"] is None
        assert next(row for row in uncovered["categories"] if row["category_name"] == "Casa")["uncovered_count"] == 1
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT revision,limit_brl FROM monthly_budget_events ORDER BY id").all() == [(1, "50.00"), (2, "0.00")]


def test_myprofit_current_amount_preserves_decimal_through_staging():
    from backend.integrations.myprofit.parser import MyProfitParser

    csv_bytes = ("Ativo;Qtd;Total atual;Setor\n"
                 "TEST3;3;1.234,567890123;Ações\n"
                 "ZERO3;1;0;FIIs\n"
                 "MISS3;1;;ETFs\n"
                 "BAD3;1;NaN;Criptomoeda\n"
                 "AMB3;1;1.234;RDB\n").encode()
    rows, report = MyProfitParser(csv_bytes).parse_ativos()
    assert not report["errors"]
    assert [row["total_atual"] for row in rows] == ["1234.567890123", "0", None, None, None]


def test_password_change_rolls_back_hash_and_version_on_audit_failure(watchlist_db):
    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "29ba531c8e74")
    password = "synthetic-password-old"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).where(UserModel.id == ids[0]).values(
            hashed_password=PasswordHasher().hash_password(password)))
        connection.exec_driver_sql(
            "CREATE TRIGGER test_security_event_failure BEFORE INSERT ON security_events "
            "BEGIN SELECT RAISE(ABORT, 'synthetic audit failure'); END"
        )
    with TestClient(app, raise_server_exceptions=False) as client:
        login = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        assert login.status_code == 200
        token = {"Authorization": f"Bearer {login.json()['access_token']}"}
        result = client.post("/api/v1/auth/password-change", headers=token, json={
            "current_password": password, "new_password": "synthetic-password-new",
            "confirmation": "synthetic-password-new",
        })
        assert result.status_code == 503
        assert client.get(RESOURCE, headers=token).status_code == 200
        assert client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password}).status_code == 200
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM security_events").scalar_one() == 0
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM security_session_versions WHERE version>0").scalar_one() == 0


def test_monthly_budget_api_on_migrated_synthetic_schema(watchlist_db):
    from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope

    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "63e2a147bf90")
    password = "synthetic-password-old"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).where(UserModel.id == ids[0]).values(
            hashed_password=PasswordHasher().hash_password(password)))
        connection.exec_driver_sql("INSERT INTO categories(provider,name) VALUES('pierre','Mercado')")

    def certified_scope():
        with sa.orm.Session(engine) as db:
            yield SimpleNamespace(db=db, certificate=SimpleNamespace(accounts=()), begin_write=lambda _: None)

    app.dependency_overrides[require_certified_legacy_financial_scope] = certified_scope
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        assert login.status_code == 200
        auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.get("/api/v1/budget/monthly/2026-11").status_code == 401
        assert client.get("/api/v1/budget/monthly/2026-11", headers=auth).json()["planned_brl"] is None
        assert client.get("/api/v1/budget/monthly/categories", headers=auth).json() == [
            {"provider": "pierre", "name": "Mercado"}]
        saved = client.put("/api/v1/budget/monthly/limits", headers=auth, json={
            "month": "2026-11", "category_provider": "pierre", "category_name": "Mercado",
            "limit_brl": "0.00", "expected_revision": 0,
        })
        assert saved.status_code == 200 and saved.json()["revision"] == 1
        rows = client.get("/api/v1/budget/monthly/2026-11", headers=auth).json()["categories"]
        assert rows[0]["limit_brl"] == "0.00" and rows[0]["used_percent"] is None


def test_concurrent_password_changes_do_not_both_commit(watchlist_db):
    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "29ba531c8e74")
    password = "synthetic-password-old"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).where(UserModel.id == ids[0]).values(
            hashed_password=PasswordHasher().hash_password(password)))
    with TestClient(app, raise_server_exceptions=False) as client:
        login = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
        def change(new_password):
            return client.post("/api/v1/auth/password-change", headers=auth, json={
                "current_password": password, "new_password": new_password, "confirmation": new_password,
            }).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(change, ("synthetic-password-new-a", "synthetic-password-new-b")))
        assert statuses.count(204) == 1
        assert all(status in (204, 400, 401, 409, 503) for status in statuses)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM security_events").scalar_one() == 1
        assert connection.exec_driver_sql("SELECT version FROM security_session_versions WHERE user_id=?", (ids[0].hex,)).scalar_one() == 1


def test_password_change_attempt_limit_persists_across_sessions(watchlist_db):
    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "29ba531c8e74")
    password = "synthetic-password-old"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).values(
            hashed_password=PasswordHasher().hash_password(password)))
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
        body = {"current_password": "wrong", "new_password": "synthetic-password-new",
                "confirmation": "synthetic-password-new"}
        assert [client.post("/api/v1/auth/password-change", headers=auth, json=body).status_code
                for _ in range(5)] == [400] * 5
    with TestClient(app) as restarted:
        assert restarted.post("/api/v1/auth/password-change", headers=auth, json=body).status_code == 429
        assert restarted.post("/api/v1/auth/login", json={
            "email": "watchlist-1@example.test", "password": password}).status_code == 200
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT attempts FROM security_password_attempts WHERE user_id=?", (ids[0].hex,)).scalar_one() == 6


def test_recurring_expense_api_human_decisions_and_stale_evidence(watchlist_db):
    from backend.api.dependencies.auth import get_current_user
    from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope

    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "63e2a147bf90")
    password = "synthetic-password-old"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).values(
            hashed_password=PasswordHasher().hash_password(password)))
        connection.exec_driver_sql("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','a','Synthetic','BANK')")
        for name in ("Servicos", "Digital", "Pagamento de Fatura"):
            connection.exec_driver_sql("INSERT INTO categories(provider,name) VALUES('pierre',?)", (name,))
        current_month = date.today().year * 12 + date.today().month - 1
        months = [f"{(current_month - offset) // 12}-{(current_month - offset) % 12 + 1:02d}"
                  for offset in (3, 2, 1)]
        for index, month in enumerate(months):
            for kind, description, category, amount, tx_type, installment in (
                ("service", "Digital service", "Servicos",
                 "-11.00" if index == 1 else str(10 + index) + ".00", "DEBIT", None),
                ("invoice", "Pagamento de fatura", "Pagamento de Fatura", "100.00", "DEBIT", None),
                ("installment", "Monthly purchase", "Servicos", "20.00", "DEBIT", 3),
                ("refund", "Estorno", "Servicos", "5.00", "REFUND", None),
                ("transfer", "Own transfer", "Servicos", "8.00", "TRANSFER", None),
            ):
                connection.exec_driver_sql(
                    "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                    "description,category,amount,currency,date,status,type,manual_transaction,"
                    "governance_status,economic_classification,total_installments,"
                    "custom_category_provider,custom_category_name) "
                    "VALUES('pierre',?,'pierre','a',?,? ,?,'BRL',?,'POSTED',?,0,'CLASSIFIED','SAIDA',?,"
                    "CASE WHEN ?='service' THEN 'pierre' ELSE NULL END,"
                    "CASE WHEN ?='service' THEN 'Digital' ELSE NULL END)",
                    (f"{kind}-{index}", description, category, amount, month + "-05", tx_type,
                     installment, kind, kind),
                )
    def certified_scope(current_user=Depends(get_current_user)):
        if current_user.id != ids[0]:
            raise HTTPException(403, detail="synthetic owner mismatch")
        with sa.orm.Session(engine) as db:
            yield SimpleNamespace(db=db, certificate=SimpleNamespace(accounts=()), begin_write=lambda _: None)
    app.dependency_overrides[require_certified_legacy_financial_scope] = certified_scope
    with TestClient(app) as client:
        first = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        second = client.post("/api/v1/auth/login", json={"email": "watchlist-1@example.test", "password": password})
        auth = {"Authorization": f"Bearer {first.json()['access_token']}"}
        other = {"Authorization": f"Bearer {second.json()['access_token']}"}
        resource = "/api/v1/recurring-expenses"
        assert client.get(resource).status_code == 401
        assert client.get(resource, headers=other).status_code == 403
        assert client.get(resource, headers=auth).status_code == 503
        assert client.get(f"{resource}/missing/occurrences", headers=auth).status_code == 503
        command.upgrade(config, "7c8e2f19a4b6")
        statements = []
        def capture_recurring_sql(_conn, _cursor, statement, _parameters, _context, _executemany):
            if "FROM transactions" in statement:
                statements.append(statement)
        sa.event.listen(engine, "before_cursor_execute", capture_recurring_sql)
        try:
            full_response = client.get(resource, headers=auth)
        finally:
            sa.event.remove(engine, "before_cursor_execute", capture_recurring_sql)
        assert len(statements) == 1
        data = full_response.json()
        assert len(data["candidates"]) == 1
        candidate = data["candidates"][0]
        assert candidate["state"] == "CANDIDATE"
        assert candidate["category_name"] == "Digital"
        assert candidate["observed_total_brl"] == "33.00"
        assert candidate["occurrence_count"] == 3
        compact = client.get(resource, headers=auth, params={"include_occurrences": "false"})
        assert compact.status_code == 200
        assert compact.json()["estimate_summary"] == data["estimate_summary"]
        assert len(compact.content) < len(full_response.content)
        compact_candidate = compact.json()["candidates"][0]
        assert "occurrences" not in compact_candidate
        assert compact_candidate["evidence_fingerprint"] == candidate["evidence_fingerprint"]
        assert compact_candidate["occurrence_count"] == len(candidate["occurrences"])
        occurrences_url = f"{resource}/{candidate['candidate_id']}/occurrences"
        evidence = client.get(occurrences_url, headers=auth)
        assert evidence.status_code == 200
        assert evidence.json()["occurrences"] == candidate["occurrences"]
        assert evidence.json()["money_coverage"] == candidate["money_coverage"]
        assert client.get(occurrences_url).status_code == 401
        assert client.get(occurrences_url, headers=other).status_code == 403
        assert client.get(f"{resource}/missing/occurrences", headers=auth).status_code == 404
        assert client.get(occurrences_url, headers=auth, params={"as_of": "1999-01-01"}).status_code == 422
        endpoint = f"{resource}/{candidate['candidate_id']}/decision"
        body = {"decision": "CONFIRMED", "evidence_fingerprint": candidate["evidence_fingerprint"],
                "expected_revision": 0}
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda _: client.put(endpoint, headers=auth, json=body).status_code,
                                     range(2)))
        assert statuses.count(200) == 1 and all(status in (200, 409, 503) for status in statuses)
        assert client.put(endpoint, headers=auth, json=body).status_code == 409
        confirmed = client.get(resource, headers=auth).json()
        assert confirmed["candidates"][0]["state"] == "CONFIRMED"
        assert confirmed["candidates"][0]["estimated_monthly_brl"] == "12.00"
        assert confirmed["candidates"][0]["annual_equivalent_brl"] == "144.00"
        assert confirmed["estimate_summary"]["coverage"] == "COMPLETE"
        body["decision"], body["expected_revision"] = "REJECTED", 1
        assert client.put(endpoint, headers=auth, json=body).json()["revision"] == 2
        body["decision"], body["expected_revision"] = "REVIEW", 2
        assert client.put(endpoint, headers=auth, json=body).json()["revision"] == 3
        history = client.get(f"{resource}/{candidate['candidate_id']}/history", headers=auth).json()
        assert len(history) == 3
        assert history[0]["observed_total_brl"] == "33.00"
        assert history[0]["periodicity"] == "MONTHLY"
        assert len(history[0]["source_keys"]) == 3
        assert client.get(f"{resource}/{candidate['candidate_id']}/history", headers=other).status_code == 403
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                "description,category,amount,currency,date,status,type,manual_transaction,"
                "governance_status,economic_classification,custom_category_provider,custom_category_name) "
                "VALUES('pierre','service-new','pierre','a','Digital service','Servicos',"
                "'13.00','BRL',?,'POSTED','DEBIT',0,'CLASSIFIED','SAIDA','pierre','Digital')",
                (date.today().isoformat(),),
            )
        changed = next(row for row in client.get(resource, headers=auth).json()["candidates"]
                       if row["candidate_id"] == candidate["candidate_id"])
        assert changed["state"] == "REVIEW_REQUIRED" and changed["occurrence_count"] == 4
        updated_evidence = client.get(occurrences_url, headers=auth).json()
        assert updated_evidence["state"] == "REVIEW_REQUIRED"
        assert updated_evidence["evidence_fingerprint"] == changed["evidence_fingerprint"]
        assert updated_evidence["occurrence_count"] == 4
        with engine.begin() as connection:
            connection.exec_driver_sql("UPDATE transactions SET custom_description='Digital service revised' "
                                       "WHERE external_id IN ('service-0','service-1')")
        stale = client.get(resource, headers=auth).json()["candidates"]
        assert len(stale) == 1 and stale[0]["state"] == "STALE"
    with TestClient(app) as restarted:
        assert restarted.get(resource, headers=auth).json()["candidates"][0]["state"] == "STALE"
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM recurring_expense_events").scalar_one() == 3
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM transactions").scalar_one() == 16


def test_data_quality_api_certified_month_and_owner(watchlist_db):
    from backend.api.dependencies.auth import get_current_user
    from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope

    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "7c8e2f19a4b6")
    password = "synthetic-quality-password"
    month = date.today().strftime("%Y-%m")
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).values(
            hashed_password=PasswordHasher().hash_password(password)))
        connection.exec_driver_sql("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','a','Synthetic','BANK')")
        for external_id, value, status, governance, classification, tx_type in (
            ("one", "10.00", "POSTED", "CLASSIFIED", "SAIDA", "DEBIT"),
            ("two", "10.00", "PENDING", "PENDING", None, "PIX"),
            ("three", "15.00", "POSTED", "CLASSIFIED", "SAIDA", "REFUND"),
        ):
            connection.exec_driver_sql(
                "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                "description,amount,currency,date,status,type,manual_transaction,governance_status,economic_classification) "
                "VALUES('pierre',?,'pierre','a','Synthetic',?,'BRL',?,?,?,0,?,?)",
                (external_id, value, month + "-01", status, tx_type, governance, classification))

    def certified_scope(current_user=Depends(get_current_user)):
        if current_user.id != ids[0]:
            raise HTTPException(403, detail="synthetic owner mismatch")
        with sa.orm.Session(engine) as db:
            yield SimpleNamespace(db=db, certificate=SimpleNamespace(accounts=(SimpleNamespace(
                provider="pierre", external_id="a", monetary_authority=None),)))

    app.dependency_overrides[require_certified_legacy_financial_scope] = certified_scope
    with TestClient(app) as client:
        first = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        second = client.post("/api/v1/auth/login", json={"email": "watchlist-1@example.test", "password": password})
        auth = {"Authorization": f"Bearer {first.json()['access_token']}"}
        other = {"Authorization": f"Bearer {second.json()['access_token']}"}
        url = f"/api/v1/governance/data-quality/monthly/{month}"
        assert client.get(url).status_code == 401
        assert client.get(url, headers=other).status_code == 403
        data = client.get(url, headers=auth).json()
        assert data["transactions_analyzed"] == 3
        assert data["mode"] == "RECOMPUTED_CURRENT_STATE"
        assert data["issue_occurrences"] == 2 and data["affected_transactions"] == 2
        assert len(data["rows"]) == 3
        assert client.get(url, headers=auth, params={"source": "unknown"}).status_code == 422
        filtered = client.get(url, headers=auth, params={"transaction_type": "PIX", "result": "INDETERMINATE",
                                                        "rule_id": "GOV.PIX.v1"}).json()
        assert filtered["filtered_transactions"] == 1
        assert filtered["rows"][0]["external_id"] == "two"
        empty = client.get(f"/api/v1/governance/data-quality/monthly/2001-01", headers=auth).json()
        assert empty["transactions_analyzed"] == 0
        assert all(rule["quality_percent"] is None for rule in empty["rules"])
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM transactions").scalar_one() == 3


def test_owned_categories_migration_identity_revision_and_owner(watchlist_db):
    from backend.api.dependencies.auth import get_current_user
    from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
    from backend.domains.pierre.owned_categories import owned_labels
    from backend.application.services.local_ledger_scope import inventory

    config, engine, ids, _ = watchlist_db
    command.upgrade(config, "7c8e2f19a4b6")
    password = "synthetic-category-password"
    with engine.begin() as connection:
        connection.execute(sa.update(UserModel.__table__).values(
            hashed_password=PasswordHasher().hash_password(password)))
        connection.exec_driver_sql("INSERT INTO categories(provider,name) VALUES('pierre','Servicos')")
        connection.exec_driver_sql("INSERT INTO accounts(provider,external_id,name,type) VALUES('pierre','a','Synthetic','BANK')")

    def certified_scope(current_user=Depends(get_current_user)):
        with sa.orm.Session(engine) as db:
            db.info["owned_category_labels"] = owned_labels(db, current_user.id)
            def begin_write(_):
                db.rollback()
                db.execute(sa.text("BEGIN IMMEDIATE"))
            yield SimpleNamespace(db=db, certificate=SimpleNamespace(user_id=current_user.id, accounts=()),
                                  begin_write=begin_write, revalidate=lambda _: None)

    app.dependency_overrides[require_certified_legacy_financial_scope] = certified_scope
    resource = "/api/v1/categories/own"
    with TestClient(app) as client:
        first = client.post("/api/v1/auth/login", json={"email": "watchlist-0@example.test", "password": password})
        second = client.post("/api/v1/auth/login", json={"email": "watchlist-1@example.test", "password": password})
        a = {"Authorization": f"Bearer {first.json()['access_token']}"}
        b = {"Authorization": f"Bearer {second.json()['access_token']}"}
        assert client.get(resource).status_code == 401
        assert client.get(resource, headers=a).status_code == 503
        command.upgrade(config, "21b6d8a0e4c9")
        assert client.get(resource, headers=a).json() == []
        one = client.post(resource, headers=a, json={"display_name": "Servicos"})
        assert one.status_code == 201, one.text
        key = one.json()["name"]
        assert key.startswith("own_") and one.json()["revision"] == 1
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                "description,category,amount,currency,date,status,type,manual_transaction,"
                "governance_status,economic_classification,custom_category_provider,custom_category_name) "
                "VALUES('pierre','own-test','pierre','a','Service','Servicos',10,'BRL',"
                "'2026-11-05','POSTED','DEBIT',0,'CLASSIFIED','SAIDA','finanalytics',?)", (key,))
            connection.exec_driver_sql(
                "INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                "description,category,amount,currency,date,status,type,manual_transaction,"
                "governance_status,economic_classification) "
                "VALUES('pierre','external-test','pierre','a','Service','Servicos',11,'BRL',"
                "'2026-11-05','POSTED','DEBIT',0,'CLASSIFIED','SAIDA')")
        limit = client.put("/api/v1/budget/monthly/limits", headers=a, json={
            "month": "2026-11", "category_provider": "finanalytics", "category_name": key,
            "limit_brl": "25.00", "expected_revision": 0})
        assert limit.status_code == 200, limit.text
        assert client.get(resource, headers=b).json() == []
        assert client.post(resource, headers=a, json={"display_name": "  SERVICOS  "}).status_code == 409
        assert client.post(resource, headers=a, json={"display_name": "Serviços"}).status_code == 409
        with ThreadPoolExecutor(max_workers=2) as pool:
            create_statuses = list(pool.map(
                lambda _: client.post(resource, headers=a, json={"display_name": "Concorrente"}).status_code,
                range(2)))
        assert sorted(create_statuses) == [201, 409]
        other = client.post(resource, headers=b, json={"display_name": "Servicos"})
        assert other.status_code == 201 and other.json()["name"] != key
        assert all(row["name"] != key for row in client.get("/api/v1/categories", headers=b).json())
        renamed = client.put(f"{resource}/{key}", headers=a,
                             json={"display_name": "Assinaturas", "expected_revision": 1})
        assert renamed.status_code == 200 and renamed.json()["revision"] == 2
        categories = client.get("/api/v1/categories", headers=a).json()
        assert any(row["name"] == key and row["display_name"] == "Assinaturas" for row in categories)
        budget = client.get("/api/v1/budget/monthly/2026-11", headers=a).json()
        own_limit = next(row for row in budget["categories"] if row["category_name"] == key)
        assert own_limit["category_display_name"] == "Assinaturas" and own_limit["limit_brl"] == "25.00"
        assert any(row["category_provider"] == "pierre" and row["category_name"] == "Servicos"
                   for row in budget["categories"])
        assert client.put(f"{resource}/{key}", headers=a,
                          json={"display_name": "Outro", "expected_revision": 1}).status_code == 409
        assert client.put(f"{resource}/{key}", headers=b,
                          json={"display_name": "Outro", "expected_revision": 2}).status_code == 404
        archived = client.put(f"{resource}/{key}/archive", headers=a,
                              json={"archived": True, "expected_revision": 2})
        assert archived.status_code == 200 and archived.json()["archived"]
        assert all(row["name"] != key for row in client.get("/api/v1/budget/monthly/categories", headers=a).json())
        assert next(row for row in client.get("/api/v1/budget/monthly/2026-11", headers=a).json()["categories"]
                    if row["category_name"] == key)["limit_brl"] == "25.00"
        assert client.put(f"{resource}/{key}/archive", headers=a,
                          json={"archived": False, "expected_revision": 3}).status_code == 200
        assert [event["action"] for event in client.get(f"{resource}/{key}/history", headers=a).json()] == [
            "CREATE", "RENAME", "ARCHIVE", "REACTIVATE"]
        assert client.get(f"{resource}/{key}/history", headers=b).status_code == 404

    with sa.orm.Session(engine) as db:
        assert owned_labels(db, ids[0])[key]["display_name"] == "Assinaturas"
        assert owned_labels(db, ids[1]).get(key) is None
        assert inventory(db)["transaction_count"] == 2
        from backend.domains.health.repository import HealthFinancialQuery
        from backend.domains.pierre.monetary import LedgerMoneyResolver
        db.info["owned_category_labels"] = owned_labels(db, ids[0])
        health_categories = HealthFinancialQuery(LedgerMoneyResolver(), include_customizations=True).get_category_expenses(
            db, datetime(2026, 11, 1), datetime(2026, 12, 1))
        assert {row["category"] for row in health_categories} == {"Assinaturas · própria", "Servicos"}
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "21b6d8a0e4c9"
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM owned_category_events").scalar_one() == 6
        assert connection.exec_driver_sql("SELECT custom_category_name FROM transactions WHERE external_id='own-test'").scalar_one() == key
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM categories WHERE provider='pierre'").scalar_one() == 1
