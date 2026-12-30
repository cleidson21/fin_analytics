"""Shared helpers: disposable SQLite images produced by the OFFICIAL Alembic chain.

Never use `Base.metadata.create_all` for Data Hub scenarios: the schema must be exactly what
`alembic upgrade` yields on the operational revision (`e4b6a2c9d713`) plus the Data Hub revision.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def chain_evidence() -> dict:
    """Build the images once per pytest process in an isolated subprocess."""
    completed = subprocess.run(
        [sys.executable, "-m", "tests.support.data_hub_chain_fixture"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=600,
    )
    last = [line for line in completed.stdout.splitlines() if line.startswith("{")]
    if completed.returncode != 0 or not last:
        raise RuntimeError(f"Official chain fixture failed: {completed.stdout[-400:]} {completed.stderr[-400:]}")
    evidence = json.loads(last[-1])
    if "fatal" in evidence:
        raise RuntimeError(evidence["fatal"])
    # The builder lives in its own disposable root; adopt the images into this process' root
    # (SQLite access is guarded per root) and discard the builder's root.
    from backend.database.disposable import disposable_roots

    destination = disposable_roots()[-1].path / "dh-chain-images"
    destination.mkdir(exist_ok=True)
    source_root = Path(evidence["root"])
    for name in ("pre", "head"):
        copied = destination / f"{name}.sqlite"
        shutil.copyfile(evidence[name], copied)
        evidence[name] = str(copied)
    if source_root.name.startswith("finanalytics-disposable-"):
        shutil.rmtree(source_root, ignore_errors=True)
    return evidence


def _enable_foreign_keys(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def make_engine(path: Path):
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", _enable_foreign_keys)
    return engine


def build_env(tmp_path: Path, *, image: str = "head", confirmation_enabled: bool = True) -> dict:
    """Copy an official-chain image and wire the real Data Hub router over it."""
    from backend.api.dependencies.auth import get_current_user
    from backend.api.routers import data_hub
    from backend.application.dtos.user_response_dto import UserResponseDTO
    from backend.domain.enums.user_role import UserRole
    from backend.domains.data_hub.upload_guard import DataHubMultipartLimitMiddleware
    from backend.infrastructure.persistence.models.user import UserModel

    evidence = chain_evidence()
    target = tmp_path / f"{image}.sqlite"
    shutil.copyfile(evidence[image], target)
    engine = make_engine(target)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as db:
        owner_id = db.execute(select(UserModel.id)).scalar_one()
    if not isinstance(owner_id, uuid.UUID):
        owner_id = uuid.UUID(str(owner_id))

    def dto(user_id: uuid.UUID) -> UserResponseDTO:
        return UserResponseDTO(
            id=user_id, name="Synthetic Holder", email=evidence["email"], role=UserRole.VIEWER,
            is_active=True, is_verified=True,
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc), last_login_at=None,
        )

    actor = [dto(owner_id)]
    app = FastAPI()
    app.add_middleware(DataHubMultipartLimitMiddleware)
    app.include_router(data_hub.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: actor[0]
    app.dependency_overrides[data_hub.get_data_hub_confirmation_enabled] = lambda: confirmation_enabled

    def _db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[data_hub.get_data_hub_db] = _db
    return {
        "client": TestClient(app),
        "Session": Session,
        "engine": engine,
        "path": target,
        "owner_id": owner_id,
        "set_actor": lambda user_id: actor.__setitem__(0, dto(user_id)),
        "evidence": evidence,
    }


ACCOUNT_BANK = "pierre:synthetic-account"
ACCOUNT_CARD = "pierre:synthetic-card"


def ofx_xml(txns: str, *, fid: str = "0341", acct: str = "12345-6", cur: str = "BRL") -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<OFX><SIGNONMSGSRSV1><SONRS><FI><FID>{fid}</FID></FI></SONRS></SIGNONMSGSRSV1>"
        f"<BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>{cur}</CURDEF>"
        f"<BANKACCTFROM><ACCTID>{acct}</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>"
        f"<BANKTRANLIST><DTSTART>20260301</DTSTART><DTEND>20260331</DTEND>{txns}</BANKTRANLIST>"
        "</STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"
    ).encode("utf-8")


def ofx_txn(fitid: str, date: str, amount: str, name: str, kind: str = "DEBIT") -> str:
    return (
        f"<STMTTRN><TRNTYPE>{kind}</TRNTYPE><DTPOSTED>{date}</DTPOSTED><TRNAMT>{amount}</TRNAMT>"
        f"<FITID>{fitid}</FITID><NAME>{name}</NAME></STMTTRN>"
    )


def ofx_sgml(acct: str = "CARD-9001") -> bytes:
    header = b"OFXHEADER:100\r\nDATA:OFXSGML\r\nVERSION:102\r\nENCODING:USASCII\r\nCHARSET:1252\r\n\r\n"
    body = (
        f"<OFX><FI><FID>0001</FI><CURDEF>BRL<CCACCTFROM><ACCTID>{acct}</CCACCTFROM>"
        "<BANKTRANLIST><DTSTART>20260301<DTEND>20260331"
        "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260309<TRNAMT>-15.00<FITID>SGML-1<MEMO>Padaria Cartao</STMTTRN>"
        "</BANKTRANLIST></OFX>"
    ).encode("cp1252")
    return header + body


def create_link(client, account: str, *, ns="OFX", institution="0341", external="12345-6",
                currency="BRL", confirm=True, note="Titular anexou o extrato da conta") -> dict:
    response = client.post(
        "/api/v1/governance/data-hub/links",
        json={
            "canonical_account_id": account, "source_namespace": ns,
            "institution_code": institution, "external_account_id": external,
            "currency_code": currency, "grant_confirm_capability": confirm,
            "ownership_evidence_note": note,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def stage_run(client, link: dict, content: bytes, *, fmt="OFX_XML", institution="0341",
              external="12345-6", layout=None, filename="extrato.ofx") -> dict:
    data = {
        "file_format": fmt, "institution_code": institution, "external_account_id": external,
        "declared_currency": "BRL", "ownership_declaration_acknowledged": "true",
        "account_link_id": link["link_id"],
    }
    if layout:
        data["layout_id"] = layout
    response = client.post(
        "/api/v1/governance/data-hub/runs", files={"file": (filename, content, "application/octet-stream")}, data=data,
    )
    assert response.status_code == 201, response.text
    return response.json()


def confirm_run(client, preview: dict, key: str, *, expect: int = 200):
    response = client.post(
        f"/api/v1/governance/data-hub/runs/{preview['run_id']}/confirm",
        json={
            "expected_revision": preview["revision"], "preview_digest": preview["preview_digest"],
            "idempotency_key": key, "confirmed_by_holder": True,
        },
    )
    assert response.status_code == expect, response.text
    return response.json()


def decide(client, preview: dict, decisions: list[dict]) -> dict:
    response = client.put(
        f"/api/v1/governance/data-hub/runs/{preview['run_id']}/decisions",
        json={"expected_revision": preview["revision"], "preview_digest": preview["preview_digest"],
              "decisions": decisions},
    )
    assert response.status_code == 200, response.text
    return response.json()


def build_env_anywhere(**kwargs) -> dict:
    """`build_env` for tests without the tmp_path fixture (still inside the pytest disposable root)."""
    from backend.database.disposable import disposable_roots

    directory = disposable_roots()[-1].path / f"dh-{uuid.uuid4().hex[:8]}"
    directory.mkdir()
    return build_env(directory, **kwargs)
