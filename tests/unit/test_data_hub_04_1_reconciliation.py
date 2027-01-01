"""Tests for Data Hub 04.1 — Governed Read-Only Multi-Origin Reconciliation Proposals.

Runs both pure engine adversarial tests and FastAPI integration tests against a disposable
SQLite image created by the OFFICIAL Alembic chain (`e4b6a2c9d713` -> `f2c8d4a1b905`).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import uuid

from sqlalchemy import select

from backend.domains.data_hub.models import (
    DataHubObservedEntryModel,
    DataHubStagedEntryModel,
    DataHubStagingRunModel,
)
from backend.domains.data_hub.reconciliation_engine import (
    ReconciliationObservation,
    SourceCoverageWindow,
    generate_reconciliation_proposals,
)
from backend.domains.pierre.models import Transaction
from tests.support.data_hub_chain import (
    ACCOUNT_BANK,
    build_env,
    create_link,
    ofx_txn,
    ofx_xml,
    stage_run,
)

API = "/api/v1/governance/data-hub"


def _obs(
    ref: str,
    source: str,
    account: str,
    source_id: str | None,
    amount: str,
    description: str,
    *,
    owner: str = "owner-1",
    institution: str | None = "0341",
    ext_acct: str | None = "12345-6",
    account_type: str = "CHECKING",
    currency: str = "BRL",
    occurred_on: date = date(2026, 12, 10),
    role: str = "ORDINARY",
    status: str = "POSTED",
    reversal_of: str | None = None,
) -> ReconciliationObservation:
    return ReconciliationObservation(
        ref=ref,
        owner_id=owner,
        source_namespace=source,
        authority=(
            "CERTIFIED_PIERRE_LEDGER"
            if source == "PIERRE"
            else "OBSERVED_FROM_GOVERNED_DOCUMENT"
        ),
        in_certified_ledger=(source == "PIERRE"),
        institution_code=None if source == "PIERRE" else institution,
        external_account_id=None if source == "PIERRE" else ext_acct,
        canonical_account_id=account,
        canonical_account_name=account,
        account_type=account_type,
        source_id=source_id,
        occurred_on=occurred_on,
        amount=Decimal(amount),
        currency=currency,
        description=description,
        role=role,
        status=status,
        source_reversal_of=reversal_of,
    )


def test_reconciliation_engine_classifications_and_zero_writes() -> None:
    rows = [
        # Cross-source probable duplicate (Pierre vs OFX)
        _obs("p-1", "PIERRE", "pierre:chk", "p1", "-50.00", "Mercado Central"),
        _obs("o-1", "OFX", "pierre:chk", "fit-1", "-50.00", "Compra Debito Loja 7"),
        # Exact same-source repeat (auto-classified, no human review needed)
        _obs("o-1-dup", "OFX", "pierre:chk", "fit-1", "-50.00", "Compra Debito Loja 7"),
        # Same-source identity divergence (changed amount)
        _obs("o-div-a", "OFX", "pierre:chk", "fit-div", "-20.00", "Cafe"),
        _obs("o-div-b", "OFX", "pierre:chk", "fit-div", "-21.00", "Cafe"),
        # Same-source PENDING -> POSTED transition
        _obs("o-pend-1", "OFX", "pierre:chk", "fit-pend", "-40.00", "Restaurante", status="PENDING"),
        _obs("o-pend-2", "OFX", "pierre:chk", "fit-pend", "-40.00", "Restaurante", status="POSTED"),
        # Cross-source amount divergence (same account, date, normalized description, different amount)
        _obs("p-fee", "PIERRE", "pierre:chk", "p2", "-12.00", "Tarifa Bancaria"),
        _obs("o-fee", "OFX", "pierre:chk", "fit-fee", "-13.50", "Tarifa Bancaria"),
        # Transfer pair across distinct accounts (relationship, NOT deduplication)
        _obs("p-xfer", "PIERRE", "pierre:chk", "p3", "-200.00", "Transferencia PIX", role="TRANSFER_OUT"),
        _obs(
            "o-xfer",
            "OFX",
            "pierre:sav",
            "fit-x",
            "200.00",
            "Credito PIX",
            role="TRANSFER_IN",
            ext_acct="99999-0",
        ),
        # Credit card settlement across bank -> card (relationship, NOT deduplication)
        _obs("p-bill", "PIERRE", "pierre:chk", "p4", "-300.00", "Pagamento fatura", role="CARD_PAYMENT"),
        _obs(
            "o-bill",
            "OFX",
            "pierre:card",
            "fit-card",
            "300.00",
            "Credito fatura",
            account_type="CREDIT_CARD",
            role="CARD_CREDIT",
            ext_acct="CARD-1",
        ),
        # Reversal pair on same account (preserves both postings)
        _obs("o-orig", "OFX", "pierre:chk", "fit-orig", "-75.00", "Loja Online", occurred_on=date(2026, 12, 10)),
        _obs(
            "o-rev",
            "OFX",
            "pierre:chk",
            "fit-rev",
            "75.00",
            "Estorno Loja Online",
            occurred_on=date(2026, 12, 12),
            role="REVERSAL",
        ),
        # Unmatched CSV entry where Pierre has complete coverage -> SOURCE_GAP_CANDIDATE
        _obs("c-gap", "CSV", "pierre:chk", "c1", "100.00", "Credito isolado"),
        # Unmatched USD entry where no other source has USD coverage -> UNMATCHED_COVERAGE_UNVERIFIED
        _obs("o-usd", "OFX", "pierre:chk", "fit-usd", "-50.00", "Mercado Central", currency="USD"),
    ]
    coverages = [
        SourceCoverageWindow(
            owner_id="owner-1",
            source_namespace="PIERRE",
            authority="CERTIFIED_PIERRE_LEDGER",
            in_certified_ledger=True,
            canonical_account_id="pierre:chk",
            canonical_account_name="Conta Corrente",
            currency="BRL",
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 31),
            entry_count=4,
            complete=True,
            coverage_state="OBSERVED_COMPLETE",
        )
    ]

    result = generate_reconciliation_proposals(rows, coverages)
    assert result["financial_writes"] == 0
    assert result["financial_effects"] is None

    by_kind = result["attention_summary"]["by_kind"]
    assert by_kind["PROBABLE_DUPLICATE"] == 1
    assert by_kind["SAME_SOURCE_REPEAT"] == 1
    assert by_kind["IDENTITY_DIVERGENCE"] == 1
    assert by_kind["SOURCE_STATUS_TRANSITION_REVIEW"] == 1
    assert by_kind["AMOUNT_DIVERGENCE_CANDIDATE"] == 1
    assert by_kind["TRANSFER_PAIR_CANDIDATE"] == 1
    assert by_kind["CARD_SETTLEMENT_CANDIDATE"] == 1
    assert by_kind["REVERSAL_PAIR_CANDIDATE"] == 1
    assert by_kind["SOURCE_GAP_CANDIDATE"] == 1
    assert by_kind["UNMATCHED_COVERAGE_UNVERIFIED"] == 1

    # Every proposal must carry zero financial writes and null ledger/budget/health deltas
    for prop in result["proposals"]:
        assert prop["financial_writes"] == 0
        assert prop["financial_effects"] is None
        assert prop["certified_balance_delta"] is None
        assert prop["budget_delta"] is None
        assert prop["health_delta"] is None

    # Automated triage: SAME_SOURCE_REPEAT and UNMATCHED_COVERAGE_UNVERIFIED do not require human review
    auto_kinds = {p["kind"] for p in result["proposals"] if not p["requires_human_review"]}
    assert auto_kinds == {"SAME_SOURCE_REPEAT", "UNMATCHED_COVERAGE_UNVERIFIED"}
    assert result["attention_summary"]["auto_classified_count"] == 2
    assert result["attention_summary"]["requires_review_count"] == len(result["proposals"]) - 2


def test_same_fitid_in_different_accounts_never_collides() -> None:
    a = _obs("o-a", "OFX", "pierre:chk1", "SHARED-FITID", "-50.00", "Compra", ext_acct="111-1")
    b = _obs("o-b", "OFX", "pierre:chk2", "SHARED-FITID", "-50.00", "Compra", ext_acct="222-2")
    result = generate_reconciliation_proposals([a, b], [])
    by_kind = result["attention_summary"]["by_kind"]
    assert "IDENTITY_DIVERGENCE" not in by_kind
    assert "SAME_SOURCE_REPEAT" not in by_kind
    assert "PROBABLE_DUPLICATE" not in by_kind


def test_fastapi_reconciliation_proposals_official_chain_read_only_and_isolated(tmp_path: Path) -> None:
    env = build_env(tmp_path, confirmation_enabled=False)

    # Seed a certified Pierre transaction in ACCOUNT_BANK (2026-12-05, -125.40 BRL)
    with env["Session"]() as db:
        db.add(
            Transaction(
                provider="pierre",
                external_id="tx-reconcile-1",
                account_provider="pierre",
                account_external_id=ACCOUNT_BANK.split(":", 1)[1],
                description="Supermercado Central",
                amount=Decimal("125.40"),
                currency="BRL",
                date=datetime(2026, 12, 5, 10, 0, 0),
                status="POSTED",
                type="DEBIT",
                governance_status="CLASSIFIED",
                economic_classification="SAIDA",
            )
        )
        db.commit()
        pierre_count_before = len(db.execute(select(Transaction)).scalars().all())
        observed_count_before = len(db.execute(select(DataHubObservedEntryModel)).scalars().all())

    # Stage an OFX XML run containing a matching -125.40 BRL debit on 2026-12-05
    link = create_link(env["client"], ACCOUNT_BANK, ns="OFX", institution="0341", external="12345-6")
    xml_bytes = ofx_xml(
        ofx_txn("OFX-REC-1", "20261205", "-125.40", "COMPRA DEB SUPERMERCADO"),
        acct="12345-6",
        fid="0341",
    )
    staged = stage_run(
        env["client"],
        link,
        xml_bytes,
        fmt="OFX_XML",
        institution="0341",
        external="12345-6",
    )
    run_id = staged["run_id"]

    # 1. Compare Pierre vs staged OFX run -> detects PROBABLE_DUPLICATE on -125.40 BRL
    resp = env["client"].get(
        f"{API}/reconciliation/proposals",
        params={"month": "2026-12", "run_id": run_id, "only_ambiguous": "true"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["contract"] == "DATA_HUB_04_RECONCILIATION_PROPOSALS.v1"
    assert body["governance"]["read_only"] is True
    assert body["governance"]["financial_writes"] == 0
    assert body["governance"]["financial_effects"] is None
    assert body["governance"]["in_certified_ledger_modified"] is False
    assert body["governance"]["used_by_budget_or_balance_engines"] is False
    assert body["governance"]["used_by_health_engine"] is False

    dups = [p for p in body["items"] if p["kind"] == "PROBABLE_DUPLICATE"]
    assert len(dups) >= 1
    dup = dups[0]
    assert {e["source_namespace"] for e in dup["evidence_items"]} == {"PIERRE", "OFX"}
    assert all(e["amount"] == "-125.40" for e in dup["evidence_items"])
    assert len(body["source_coverage"]) >= 2

    # 2. Foreign/unknown run_id must be rejected with 404
    resp_other = env["client"].get(
        f"{API}/reconciliation/proposals",
        params={"run_id": str(uuid.uuid4())},
    )
    assert resp_other.status_code == 404

    # 3. Invalid month returns 422
    resp_bad_month = env["client"].get(
        f"{API}/reconciliation/proposals",
        params={"month": "2026-99"},
    )
    assert resp_bad_month.status_code == 422

    # 4. Confirm ZERO writes to Pierre transactions or Data Hub observed entries
    with env["Session"]() as db:
        assert len(db.execute(select(Transaction)).scalars().all()) == pierre_count_before
        assert len(db.execute(select(DataHubObservedEntryModel)).scalars().all()) == observed_count_before
