"""Atomic, consent-gated, precedence-aware ingestion and read queries for FinAnalytics V4 (V4-01.2 + V4-02A).

Invariants:
- Separates app owner authorization (`require_v4_owner_authorization`) from provider connection consent
  (`validate_connection_consent`), re-validating BOTH inside SQLite `BEGIN IMMEDIATE` before write.
- Scopes observation deduplication by `(owner_id, connection_id, source_namespace, idempotency_hash)`
  so two independent items with identical external ID & payload are NEVER silently deduplicated.
- Evaluates source temporal/version precedence (`source_version`, `source_updated_at`, `retrieved_at`,
  `as_of_date`):
  - Proven OLDER observations are preserved in RAW without regressing canonical `v4_transactions`.
  - Proven NEWER observations (including `PENDING -> POSTED`, legitimate `POSTED -> CANCELLED`, and
    metadata corrections) update canonical `v4_transactions`, record append-only `v4_transaction_revisions`,
    and preserve `USER_OVERRIDE`.
  - Ambiguous/tied conflicting observations are preserved in RAW and flagged `ORDER_CONFLICT`.
- Provides `ingest_normalized_batches_atomic()` for all-or-nothing multi-batch loads.
- Persists observed balances (`v4_account_balances`) preserving Decimal, type separation, timestamp,
  and explicit NULL absence (never coercing missing balances to zero).
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import json
from typing import Any, Sequence
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.domains.v4_ledger.authorization import (
    V4AuthorizationError,
    require_v4_owner_authorization,
    validate_connection_consent,
)
from backend.domains.v4_ledger.classifier import (
    load_classification_context,
    persist_auto_classification,
)
from backend.domains.v4_ledger.models import (
    V4AccountBalanceModel,
    V4AccountExternalLinkModel,
    V4AccountModel,
    V4CategoryModel,
    V4ConnectionModel,
    V4InvestmentObservationModel,
    V4InvestmentProbeModel,
    V4ObservationModel,
    V4ResourceCoverageModel,
    V4SyncRunModel,
    V4TransactionClassificationModel,
    V4TransactionModel,
    V4TransactionRevisionModel,
)
from backend.domains.v4_ledger.normalizers import (
    NormalizedBatch, NormalizedTransaction, pluggy_bill_forecast_date,
)
from backend.domains.v4_ledger.schema import ensure_v4_schema_ready

_TRACKED_TX_FIELDS = (
    "status",
    "raw_status",
    "status_interpretation",
    "amount_decimal",
    "currency_code",
    "occurred_on",
    "purchase_date",
    "posted_on",
    "official_due_date",
    "competence_month",
    "direction",
    "raw_description",
    "merchant_name",
    "raw_provider_category_id",
    "raw_provider_category_name",
    "bill_external_id",
    "installment_number",
    "total_installments",
    "provider_id",
    "source_updated_at",
    "source_version",
)


def owner_hex(owner_id: uuid.UUID | str) -> str:
    return owner_id.hex if isinstance(owner_id, uuid.UUID) else str(owner_id).replace("-", "").lower()


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _tx_snapshot(tx: V4TransactionModel) -> dict[str, Any]:
    return {field: getattr(tx, field) for field in _TRACKED_TX_FIELDS}


def _compare_source_precedence(
    existing_tx: V4TransactionModel,
    norm_tx: NormalizedTransaction,
    batch: NormalizedBatch,
) -> str:
    """Return 'NEWER', 'OLDER', or 'AMBIGUOUS' based on provider version & temporal evidence."""
    # 1. Explicit monotonic source_version when present on both
    if existing_tx.source_version is not None and norm_tx.source_version is not None:
        if norm_tx.source_version > existing_tx.source_version:
            return "NEWER"
        if norm_tx.source_version < existing_tx.source_version:
            return "OLDER"

    # 2. Explicit source_updated_at when present on both
    cur_upd = _parse_iso_dt(existing_tx.source_updated_at)
    inc_upd = _parse_iso_dt(norm_tx.source_updated_at)
    if cur_upd is not None and inc_upd is not None:
        if inc_upd > cur_upd:
            return "NEWER"
        if inc_upd < cur_upd:
            return "OLDER"

    # 3. Effective observation retrieval timestamp (source_updated_at fallback -> retrieved_at)
    cur_eff = cur_upd or _parse_iso_dt(existing_tx.last_retrieved_at)
    inc_eff = inc_upd or _parse_iso_dt(batch.retrieved_at)
    if cur_eff is not None and inc_eff is not None:
        if inc_eff > cur_eff:
            return "NEWER"
        if inc_eff < cur_eff:
            return "OLDER"

    # 4. Observation snapshot date (`as_of_date`) when timestamps are tied
    cur_as_of = _parse_iso_date(existing_tx.last_as_of_date)
    inc_as_of = batch.as_of_date
    if cur_as_of is not None and inc_as_of is not None:
        if inc_as_of > cur_as_of:
            return "NEWER"
        if inc_as_of < cur_as_of:
            return "OLDER"

    return "AMBIGUOUS"


def _batch_requested_resources(batch: NormalizedBatch) -> set[str]:
    req = set(batch.requested_resources)
    if batch.accounts:
        req.add("ACCOUNTS")
    if batch.balances:
        req.add("BALANCES")
    if batch.transactions:
        req.add("TRANSACTIONS")
    if batch.investments:
        req.add("INVESTMENTS")
    return req or {"ACCOUNTS"}


def _detect_reconciliation_flag(
    db: Session,
    *,
    owner_id: str,
    account_id: str,
    account_type: str,
    connection_id: str,
    source_namespace: str,
    external_record_id: str | None,
    occurred_on: str,
    amount_decimal: str,
    currency_code: str,
    description: str,
    installment_number: int | None,
) -> tuple[str, str | None]:
    """Flag probable duplicate, reconnection without providerId, transfer, or card settlement (never auto-merge)."""
    amt = Decimal(amount_decimal)
    same_day = (
        db.execute(
            select(V4TransactionModel, V4AccountModel)
            .join(V4AccountModel, V4AccountModel.id == V4TransactionModel.account_id)
            .where(
                V4TransactionModel.owner_id == owner_id,
                V4TransactionModel.occurred_on == occurred_on,
                V4TransactionModel.currency_code == currency_code,
                V4TransactionModel.status != "CANCELLED",
            )
        )
        .all()
    )
    for peer_tx, peer_acct in same_day:
        peer_amt = Decimal(peer_tx.amount_decimal)
        if peer_tx.account_id == account_id and peer_amt == amt:
            if peer_tx.source_namespace == source_namespace:
                if peer_tx.connection_id != connection_id:
                    return ("RECONNECTION_CANDIDATE", peer_tx.id)
                if (peer_tx.external_record_id != external_record_id
                        and peer_tx.raw_description.casefold() == description.casefold()
                        and peer_tx.installment_number == installment_number):
                    return ("PROBABLE_DUPLICATE", peer_tx.id)
            if peer_tx.source_namespace != source_namespace:
                return ("PROBABLE_DUPLICATE", peer_tx.id)
        elif peer_tx.account_id != account_id and peer_amt == -amt:
            types = {account_type, peer_acct.account_type}
            if "CREDIT_CARD" in types and ("CHECKING" in types or "SAVINGS" in types):
                return ("CARD_PAYMENT_CANDIDATE", peer_tx.id)
            return ("TRANSFER_CANDIDATE", peer_tx.id)
    return ("NONE", None)


def _acquire_sqlite_write_lock(db: Session) -> None:
    """Serialize concurrent SQLite writers atomically with BEGIN IMMEDIATE."""
    bind = db.get_bind()
    if bind.dialect.name != "sqlite":
        return
    if db.in_transaction():
        db.commit()
    db.execute(text("BEGIN IMMEDIATE"))


def require_v4_ledger_mode(db: Session, *, owner_id: str, live: bool) -> None:
    """Keep LIVE financial totals and classification state in a ledger dedicated to that owner and mode."""
    is_live = V4ConnectionModel.transport_mode == "LIVE_READ"
    if db.scalar(select(V4ConnectionModel.id).where(
        V4ConnectionModel.owner_id == owner_id, ~is_live if live else is_live,
    ).limit(1)) is not None:
        raise V4AuthorizationError("V4_LEDGER_MODE_CONFLICT", status_code=409)


def _ingest_batch_in_tx(
    db: Session,
    *,
    owner_id: str,
    batch: NormalizedBatch,
    required_capability: str,
) -> dict[str, Any]:
    """Execute ingestion of a single batch inside an already-acquired write lock / transaction."""
    # Re-verify BOTH app owner authorization AND connection consent INSIDE the write lock (TOCTOU guard!)
    require_v4_owner_authorization(db, owner_id=owner_id, capability=required_capability)
    live = batch.connection.transport_mode == "LIVE_READ"
    if live != (required_capability == "sync_live_read"):
        raise V4AuthorizationError("V4_LEDGER_MODE_CONFLICT", status_code=409)
    require_v4_ledger_mode(db, owner_id=owner_id, live=live)
    now = datetime.now(timezone.utc).isoformat()
    req_resources = _batch_requested_resources(batch)

    conn = db.execute(
        select(V4ConnectionModel).where(
            V4ConnectionModel.owner_id == owner_id,
            V4ConnectionModel.provider == batch.connection.provider,
            V4ConnectionModel.external_item_id == batch.connection.external_item_id,
        )
    ).scalar_one_or_none()

    validate_connection_consent(
        owner_id=owner_id,
        provider=batch.connection.provider,
        external_item_id=batch.connection.external_item_id,
        connector_kind=batch.connection.connector_kind,
        consent_state=batch.connection.consent_state,
        consent_expires_at=batch.connection.consent_expires_at,
        authorized_resources=batch.connection.authorized_resources,
        requested_resources=req_resources,
        existing_connection=conn,
    )

    if conn is None:
        conn = V4ConnectionModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            provider=batch.connection.provider,
            external_item_id=batch.connection.external_item_id,
            institution_name=batch.connection.institution_name,
            institution_code=batch.connection.institution_code,
            connector_kind=batch.connection.connector_kind,
            transport_mode=batch.connection.transport_mode,
            authorized_resources_json=json.dumps(sorted(set(batch.connection.authorized_resources))),
            consent_state=batch.connection.consent_state,
            consent_granted_at=batch.connection.consent_granted_at or now,
            consent_expires_at=batch.connection.consent_expires_at,
            consent_revoked_at=None,
            last_synced_at=batch.connection.last_synced_at or batch.retrieved_at,
            created_at=now,
            updated_at=now,
        )
        db.add(conn)
        db.flush()
    else:
        conn.last_synced_at = batch.connection.last_synced_at or batch.retrieved_at
        conn.updated_at = now

    # 2. Resolve or create canonical accounts + revocable external links
    ext_to_account: dict[str, V4AccountModel] = {}
    accounts_created = 0
    for norm_acct in batch.accounts:
        link = db.execute(
            select(V4AccountExternalLinkModel).where(
                V4AccountExternalLinkModel.owner_id == owner_id,
                V4AccountExternalLinkModel.source_namespace == batch.source_namespace,
                V4AccountExternalLinkModel.connection_id == conn.id,
                V4AccountExternalLinkModel.external_account_id == norm_acct.external_account_id,
                V4AccountExternalLinkModel.link_state == "ACTIVE",
            )
        ).scalar_one_or_none()

        canonical: V4AccountModel | None = None
        if link is not None:
            canonical = db.get(V4AccountModel, link.account_id)
        elif norm_acct.canonical_hint_key:
            canonical = db.execute(
                select(V4AccountModel).where(
                    V4AccountModel.owner_id == owner_id,
                    V4AccountModel.name == norm_acct.canonical_hint_key,
                    V4AccountModel.currency_code == norm_acct.currency_code,
                )
            ).scalar_one_or_none()

        if canonical is None:
            canonical = V4AccountModel(
                id=str(uuid.uuid4()),
                owner_id=owner_id,
                name=norm_acct.canonical_hint_key or norm_acct.name,
                account_type=norm_acct.account_type,
                currency_code=norm_acct.currency_code,
                institution_name=norm_acct.institution_name,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.add(canonical)
            db.flush()
            accounts_created += 1

        if link is None:
            db.add(
                V4AccountExternalLinkModel(
                    id=str(uuid.uuid4()),
                    owner_id=owner_id,
                    account_id=canonical.id,
                    connection_id=conn.id,
                    source_namespace=batch.source_namespace,
                    external_account_id=norm_acct.external_account_id,
                    external_account_number_masked=norm_acct.masked_number,
                    currency_code=norm_acct.currency_code,
                    link_state="ACTIVE",
                    linked_at=now,
                )
            )
            db.flush()
        ext_to_account[norm_acct.external_account_id] = canonical

    # 2b. Observed balances (preserving Decimal, type, timestamp, provenance, freshness, explicit NULL absence)
    balances_inserted = 0
    balances_replayed = 0
    for norm_bal in batch.balances:
        acct = ext_to_account.get(norm_bal.external_account_id)
        if acct is None:
            continue
        bal_hash = norm_bal.idempotency_hash
        existing_bal_obs = db.execute(
            select(V4ObservationModel).where(
                V4ObservationModel.owner_id == owner_id,
                V4ObservationModel.connection_id == conn.id,
                V4ObservationModel.source_namespace == batch.source_namespace,
                V4ObservationModel.idempotency_hash == bal_hash,
            )
        ).scalar_one_or_none()
        if existing_bal_obs is not None:
            balances_replayed += 1
            continue

        obs = V4ObservationModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            connection_id=conn.id,
            account_id=acct.id,
            source_namespace=batch.source_namespace,
            resource_kind="BALANCE",
            external_record_id=f"{norm_bal.external_account_id}:{norm_bal.balance_type}",
            provider_id=None,
            idempotency_hash=bal_hash,
            raw_payload_json=json.dumps(norm_bal.raw_payload, sort_keys=True, ensure_ascii=False, default=str),
            observed_at=norm_bal.reference_at,
            retrieved_at=batch.retrieved_at,
            freshness_state=norm_bal.freshness_state,
        )
        db.add(obs)
        db.flush()
        db.add(
            V4AccountBalanceModel(
                id=str(uuid.uuid4()),
                owner_id=owner_id,
                connection_id=conn.id,
                account_id=acct.id,
                observation_id=obs.id,
                source_namespace=batch.source_namespace,
                balance_type=norm_bal.balance_type,
                amount_decimal=format(norm_bal.amount, "f") if norm_bal.amount is not None else None,
                currency_code=norm_bal.currency_code,
                reference_at=norm_bal.reference_at,
                availability_state=norm_bal.availability_state,
                freshness_state=norm_bal.freshness_state,
                observed_at=batch.retrieved_at,
            )
        )
        balances_inserted += 1

    # 3. Observations + canonical transactions with batch preloading (eliminates N+1 SQL per row!)
    tx_inserted = 0
    tx_updated = 0
    tx_replayed = 0
    tx_stale_ignored = 0
    tx_conflicts = 0

    cls_ctx = load_classification_context(db, owner_id=owner_id) if batch.transactions else None
    batch_tx_hashes = {nt.idempotency_hash for nt in batch.transactions}
    existing_obs_hashes: set[str] = (
        set(
            db.execute(
                select(V4ObservationModel.idempotency_hash).where(
                    V4ObservationModel.owner_id == owner_id,
                    V4ObservationModel.connection_id == conn.id,
                    V4ObservationModel.source_namespace == batch.source_namespace,
                    V4ObservationModel.idempotency_hash.in_(batch_tx_hashes),
                )
            )
            .scalars()
            .all()
        )
        if batch_tx_hashes
        else set()
    )

    batch_ext_ids = {nt.external_record_id for nt in batch.transactions if nt.external_record_id is not None}
    existing_tx_by_key: dict[tuple[str, str], V4TransactionModel] = (
        {
            (row.account_id, row.external_record_id): row
            for row in db.execute(
                select(V4TransactionModel).where(
                    V4TransactionModel.owner_id == owner_id,
                    V4TransactionModel.connection_id == conn.id,
                    V4TransactionModel.source_namespace == batch.source_namespace,
                    V4TransactionModel.external_record_id.in_(batch_ext_ids),
                )
            )
            .scalars()
            .all()
            if row.external_record_id is not None
        }
        if batch_ext_ids
        else {}
    )

    previous_observation_ids = {row.latest_observation_id for row in existing_tx_by_key.values()}
    operations_by_observation_id = {
        row_id: json.loads(payload).get("operationType")
        for row_id, payload in db.execute(select(
            V4ObservationModel.id, V4ObservationModel.raw_payload_json,
        ).where(
            V4ObservationModel.owner_id == owner_id,
            V4ObservationModel.connection_id == conn.id,
            V4ObservationModel.id.in_(previous_observation_ids),
        ))
    } if previous_observation_ids and (batch_tx_hashes - existing_obs_hashes) and batch.source_namespace == "PLUGGY" else {}

    batch_dates = {nt.occurred_on.isoformat() for nt in batch.transactions}
    peers_by_date_ccy: dict[tuple[str, str], list[tuple[V4TransactionModel, str]]] = {}
    if batch_dates:
        for peer_tx, peer_acct_type in db.execute(
            select(V4TransactionModel, V4AccountModel.account_type)
            .join(V4AccountModel, V4AccountModel.id == V4TransactionModel.account_id)
            .where(
                V4TransactionModel.owner_id == owner_id,
                V4TransactionModel.occurred_on.in_(batch_dates),
                V4TransactionModel.status != "CANCELLED",
            )
        ).all():
            peers_by_date_ccy.setdefault((peer_tx.occurred_on, peer_tx.currency_code), []).append(
                (peer_tx, peer_acct_type)
            )

    for norm_tx in batch.transactions:
        acct = ext_to_account.get(norm_tx.external_account_id)
        if acct is None:
            continue

        idem_hash = norm_tx.idempotency_hash
        if idem_hash in existing_obs_hashes:
            tx_replayed += 1
            continue
        existing_obs_hashes.add(idem_hash)

        existing_tx: V4TransactionModel | None = (
            existing_tx_by_key.get((acct.id, norm_tx.external_record_id))
            if norm_tx.external_record_id is not None
            else None
        )

        precedence = _compare_source_precedence(existing_tx, norm_tx, batch) if existing_tx else None
        obs = V4ObservationModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            connection_id=conn.id,
            account_id=acct.id,
            source_namespace=batch.source_namespace,
            resource_kind="TRANSACTION",
            external_record_id=norm_tx.external_record_id,
            provider_id=norm_tx.provider_id,
            idempotency_hash=idem_hash,
            raw_payload_json=json.dumps(norm_tx.raw_payload, sort_keys=True, ensure_ascii=False, default=str),
            observed_at=norm_tx.occurred_on.isoformat(),
            retrieved_at=batch.retrieved_at,
            freshness_state="STALE" if precedence == "OLDER" else "UNKNOWN" if precedence == "AMBIGUOUS" else "FRESH",
            supersedes_observation_id=existing_tx.latest_observation_id
            if existing_tx is not None and precedence == "NEWER" else None,
        )
        db.add(obs)
        db.flush()

        amt_text = format(norm_tx.amount, "f")
        src_op = norm_tx.raw_payload.get("operationType") if batch.source_namespace == "PLUGGY" else None

        if existing_tx is not None:
            if precedence == "OLDER":
                tx_stale_ignored += 1
                continue
            if precedence == "AMBIGUOUS":
                existing_tx.reconciliation_flag = "ORDER_CONFLICT"
                existing_tx.updated_at = now
                tx_conflicts += 1
                continue

            before = _tx_snapshot(existing_tx)
            previous_operation = operations_by_observation_id.get(existing_tx.latest_observation_id)
            before["operation_type"] = previous_operation
            previous_bucket = existing_tx.occurred_on, existing_tx.currency_code
            candidate_values = {
                "status": norm_tx.status,
                "raw_status": norm_tx.raw_status,
                "status_interpretation": norm_tx.status_interpretation,
                "amount_decimal": amt_text,
                "occurred_on": norm_tx.occurred_on.isoformat(),
                "purchase_date": norm_tx.purchase_date.isoformat() if norm_tx.purchase_date else existing_tx.purchase_date,
                "posted_on": norm_tx.posted_on.isoformat() if norm_tx.posted_on else None,
                "official_due_date": (
                    norm_tx.official_due_date.isoformat()
                    if norm_tx.official_due_date
                    else existing_tx.official_due_date
                    if norm_tx.bill_external_id in {None, existing_tx.bill_external_id}
                    else None
                ),
                "competence_month": norm_tx.occurred_on.strftime("%Y-%m"),
                "direction": norm_tx.direction,
                "raw_description": norm_tx.raw_description,
                "merchant_name": norm_tx.merchant_name,
                "raw_provider_category_id": norm_tx.raw_provider_category_id,
                "raw_provider_category_name": norm_tx.raw_provider_category_name,
                "bill_external_id": norm_tx.bill_external_id or existing_tx.bill_external_id,
                "installment_number": (norm_tx.installment_number if norm_tx.installment_number is not None
                                       else existing_tx.installment_number),
                "total_installments": (norm_tx.total_installments if norm_tx.total_installments is not None
                                       else existing_tx.total_installments),
                "provider_id": norm_tx.provider_id,
                "source_updated_at": norm_tx.source_updated_at,
                "source_version": norm_tx.source_version,
            }
            changed_fields = sorted(
                field for field, new_val in candidate_values.items() if before[field] != new_val
            )
            if src_op != previous_operation:
                changed_fields.append("operation_type")
            material_changes = [f for f in changed_fields if f not in {"source_updated_at", "source_version"}]
            for field, new_val in candidate_values.items():
                setattr(existing_tx, field, new_val)
            existing_tx.latest_observation_id = obs.id
            operations_by_observation_id[obs.id] = src_op
            current_bucket = existing_tx.occurred_on, existing_tx.currency_code
            if current_bucket != previous_bucket or existing_tx.status != before["status"]:
                if previous_bucket in peers_by_date_ccy:
                    peers_by_date_ccy[previous_bucket] = [
                        pair for pair in peers_by_date_ccy[previous_bucket] if pair[0].id != existing_tx.id
                    ]
                if existing_tx.status != "CANCELLED":
                    peers_by_date_ccy.setdefault(current_bucket, []).append((existing_tx, acct.account_type))
            existing_tx.last_retrieved_at = batch.retrieved_at
            existing_tx.last_as_of_date = batch.as_of_date.isoformat() if batch.as_of_date else existing_tx.last_as_of_date
            if existing_tx.reconciliation_flag == "ORDER_CONFLICT":
                existing_tx.reconciliation_flag = "NONE"
            existing_tx.updated_at = now

            if material_changes:
                existing_tx.revision += 1
                after = {**_tx_snapshot(existing_tx), "operation_type": src_op}
                db.add(
                    V4TransactionRevisionModel(
                        id=str(uuid.uuid4()),
                        transaction_id=existing_tx.id,
                        owner_id=owner_id,
                        revision_number=existing_tx.revision,
                        observation_id=obs.id,
                        changed_fields_json=json.dumps(changed_fields),
                        before_json=json.dumps(before, sort_keys=True, ensure_ascii=False),
                        after_json=json.dumps(after, sort_keys=True, ensure_ascii=False),
                        recorded_at=now,
                    )
                )
                db.flush()
                persist_auto_classification(
                    db, owner_id=owner_id, tx=existing_tx, account_type=acct.account_type,
                    ctx=cls_ctx, source_operation=src_op,
                )
                tx_updated += 1
            else:
                tx_replayed += 1
            continue

        occ_iso = norm_tx.occurred_on.isoformat()
        rec_flag, peer_id = "NONE", None
        amt_dec = Decimal(amt_text)
        for peer_tx, peer_acct_type in peers_by_date_ccy.get((occ_iso, norm_tx.currency_code), ()):
            peer_amt = Decimal(peer_tx.amount_decimal)
            if peer_tx.account_id == acct.id and peer_amt == amt_dec:
                if peer_tx.source_namespace == batch.source_namespace:
                    if peer_tx.connection_id != conn.id:
                        rec_flag, peer_id = "RECONNECTION_CANDIDATE", peer_tx.id
                        break
                    if (
                        peer_tx.external_record_id != norm_tx.external_record_id
                        and peer_tx.raw_description.casefold() == norm_tx.raw_description.casefold()
                        and peer_tx.installment_number == norm_tx.installment_number
                    ):
                        rec_flag, peer_id = "PROBABLE_DUPLICATE", peer_tx.id
                        break
                else:
                    rec_flag, peer_id = "PROBABLE_DUPLICATE", peer_tx.id
                    break
            elif peer_tx.account_id != acct.id and peer_amt == -amt_dec:
                types = {acct.account_type, peer_acct_type}
                if "CREDIT_CARD" in types and ("CHECKING" in types or "SAVINGS" in types):
                    rec_flag, peer_id = "CARD_PAYMENT_CANDIDATE", peer_tx.id
                else:
                    rec_flag, peer_id = "TRANSFER_CANDIDATE", peer_tx.id
                break

        tx_row = V4TransactionModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            account_id=acct.id,
            connection_id=conn.id,
            latest_observation_id=obs.id,
            source_namespace=batch.source_namespace,
            external_record_id=norm_tx.external_record_id,
            provider_id=norm_tx.provider_id,
            occurred_on=occ_iso,
            purchase_date=norm_tx.purchase_date.isoformat() if norm_tx.purchase_date else None,
            posted_on=norm_tx.posted_on.isoformat() if norm_tx.posted_on else None,
            official_due_date=norm_tx.official_due_date.isoformat() if norm_tx.official_due_date else None,
            competence_month=norm_tx.occurred_on.strftime("%Y-%m"),
            amount_decimal=amt_text,
            currency_code=norm_tx.currency_code,
            direction=norm_tx.direction,
            status=norm_tx.status,
            raw_status=norm_tx.raw_status,
            status_interpretation=norm_tx.status_interpretation,
            raw_description=norm_tx.raw_description,
            merchant_name=norm_tx.merchant_name,
            raw_provider_category_id=norm_tx.raw_provider_category_id,
            raw_provider_category_name=norm_tx.raw_provider_category_name,
            installment_number=norm_tx.installment_number,
            total_installments=norm_tx.total_installments,
            bill_external_id=norm_tx.bill_external_id,
            reconciliation_flag=rec_flag,
            reconciliation_peer_id=peer_id,
            source_updated_at=norm_tx.source_updated_at,
            source_version=norm_tx.source_version,
            last_retrieved_at=batch.retrieved_at,
            last_as_of_date=batch.as_of_date.isoformat() if batch.as_of_date else None,
            revision=1,
            created_at=now,
            updated_at=now,
        )
        db.add(tx_row)
        db.flush()
        operations_by_observation_id[obs.id] = src_op
        if norm_tx.external_record_id is not None:
            existing_tx_by_key[(acct.id, norm_tx.external_record_id)] = tx_row
        if tx_row.status != "CANCELLED":
            peers_by_date_ccy.setdefault((occ_iso, norm_tx.currency_code), []).append((tx_row, acct.account_type))
        persist_auto_classification(
            db, owner_id=owner_id, tx=tx_row, account_type=acct.account_type,
            ctx=cls_ctx, source_operation=src_op, is_new_tx=True,
        )
        tx_inserted += 1

    # 4. Idempotent investment position observations (connection-scoped!)
    inv_inserted = 0
    inv_replayed = 0
    for norm_inv in batch.investments:
        acct = ext_to_account.get(norm_inv.external_account_id)
        if acct is None:
            continue
        idem_hash = norm_inv.idempotency_hash
        existing_obs = db.execute(
            select(V4ObservationModel).where(
                V4ObservationModel.owner_id == owner_id,
                V4ObservationModel.connection_id == conn.id,
                V4ObservationModel.source_namespace == batch.source_namespace,
                V4ObservationModel.idempotency_hash == idem_hash,
            )
        ).scalar_one_or_none()
        if existing_obs is not None:
            inv_replayed += 1
            continue

        obs = V4ObservationModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            connection_id=conn.id,
            account_id=acct.id,
            source_namespace=batch.source_namespace,
            resource_kind="INVESTMENT_POSITION",
            external_record_id=norm_inv.external_record_id,
            provider_id=None,
            idempotency_hash=idem_hash,
            raw_payload_json=json.dumps(norm_inv.raw_payload, sort_keys=True, ensure_ascii=False, default=str),
            observed_at=norm_inv.as_of_date.isoformat(),
            retrieved_at=batch.retrieved_at,
            freshness_state="FRESH",
        )
        db.add(obs)
        db.flush()

        db.add(
            V4InvestmentObservationModel(
                id=str(uuid.uuid4()),
                owner_id=owner_id,
                account_id=acct.id,
                observation_id=obs.id,
                source_namespace=batch.source_namespace,
                external_record_id=norm_inv.external_record_id,
                instrument_code=norm_inv.instrument_code,
                instrument_name=norm_inv.instrument_name,
                asset_class=norm_inv.asset_class,
                quantity_decimal=format(norm_inv.quantity, "f") if norm_inv.quantity is not None else None,
                unit_value_decimal=format(norm_inv.unit_value, "f") if norm_inv.unit_value is not None else None,
                balance_decimal=format(norm_inv.balance, "f") if norm_inv.balance is not None else None,
                amount_original_decimal=(
                    format(norm_inv.amount_original, "f") if norm_inv.amount_original is not None else None
                ),
                average_price_decimal=(
                    format(norm_inv.average_price, "f") if norm_inv.average_price is not None else None
                ),
                cost_basis_status=norm_inv.cost_basis_status,
                currency_code=norm_inv.currency_code,
                as_of_date=norm_inv.as_of_date.isoformat(),
                observed_at=batch.retrieved_at,
            )
        )
        inv_inserted += 1

    # 5. Upsert explicit resource coverage per (owner, connection, account, resource_kind)
    for norm_cov in batch.coverages:
        acct = ext_to_account.get(norm_cov.external_account_id)
        if acct is None:
            continue
        existing_cov = db.execute(
            select(V4ResourceCoverageModel).where(
                V4ResourceCoverageModel.owner_id == owner_id,
                V4ResourceCoverageModel.connection_id == conn.id,
                V4ResourceCoverageModel.account_id == acct.id,
                V4ResourceCoverageModel.resource_kind == norm_cov.resource_kind,
            )
        ).scalar_one_or_none()
        lims_json = json.dumps(list(norm_cov.limitations), ensure_ascii=False)
        if existing_cov is None:
            db.add(
                V4ResourceCoverageModel(
                    id=str(uuid.uuid4()),
                    owner_id=owner_id,
                    connection_id=conn.id,
                    account_id=acct.id,
                    source_namespace=batch.source_namespace,
                    resource_kind=norm_cov.resource_kind,
                    coverage_state=norm_cov.coverage_state,
                    freshness_state=norm_cov.freshness_state,
                    period_start=norm_cov.period_start.isoformat() if norm_cov.period_start else None,
                    period_end=norm_cov.period_end.isoformat() if norm_cov.period_end else None,
                    record_count=norm_cov.record_count,
                    reason_code=norm_cov.reason_code,
                    limitations_json=lims_json,
                    evaluated_at=now,
                )
            )
        else:
            existing_cov.coverage_state = norm_cov.coverage_state
            existing_cov.freshness_state = norm_cov.freshness_state
            existing_cov.period_start = norm_cov.period_start.isoformat() if norm_cov.period_start else None
            existing_cov.period_end = norm_cov.period_end.isoformat() if norm_cov.period_end else None
            existing_cov.record_count = norm_cov.record_count
            existing_cov.reason_code = norm_cov.reason_code
            existing_cov.limitations_json = lims_json
            existing_cov.evaluated_at = now

    db.flush()
    return {
        "source_namespace": batch.source_namespace,
        "connection_id": conn.id,
        "accounts_created": accounts_created,
        "balances_inserted": balances_inserted,
        "balances_replayed_idempotently": balances_replayed,
        "transactions_inserted": tx_inserted,
        "transactions_updated": tx_updated,
        "transactions_replayed_idempotently": tx_replayed,
        "transactions_stale_ignored": tx_stale_ignored,
        "transactions_conflicts": tx_conflicts,
        "investments_inserted": inv_inserted,
        "investments_replayed_idempotently": inv_replayed,
    }


def ingest_normalized_batch(
    db: Session,
    *,
    owner_id: str,
    batch: NormalizedBatch,
    required_capability: str = "ingest_synthetic",
) -> dict[str, Any]:
    """Atomically ingest a single normalized batch inside BEGIN IMMEDIATE with consent & precedence guards."""
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability=required_capability)
    # Pre-lock consent validation (re-checked inside lock to eliminate TOCTOU race!)
    validate_connection_consent(
        owner_id=owner_id,
        provider=batch.connection.provider,
        external_item_id=batch.connection.external_item_id,
        connector_kind=batch.connection.connector_kind,
        consent_state=batch.connection.consent_state,
        consent_expires_at=batch.connection.consent_expires_at,
        authorized_resources=batch.connection.authorized_resources,
        requested_resources=_batch_requested_resources(batch),
        existing_connection=None,
    )
    _acquire_sqlite_write_lock(db)
    try:
        res = _ingest_batch_in_tx(db, owner_id=owner_id, batch=batch, required_capability=required_capability)
        db.commit()
        return res
    except Exception:
        db.rollback()
        raise


def ingest_normalized_batches_atomic(
    db: Session,
    *,
    owner_id: str,
    batches: Sequence[NormalizedBatch],
    required_capability: str = "ingest_synthetic",
) -> list[dict[str, Any]]:
    """All-or-nothing atomic ingestion of multiple batches (e.g. composite synthetic fixture load)."""
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability=required_capability)
    _acquire_sqlite_write_lock(db)
    try:
        results = [
            _ingest_batch_in_tx(db, owner_id=owner_id, batch=b, required_capability=required_capability)
            for b in batches
        ]
        db.commit()
        return results
    except Exception:
        db.rollback()
        raise


def _latest_owner_balances(db: Session, *, owner_id: str) -> list[dict[str, Any]]:
    rows = (
        db.execute(
            select(V4AccountBalanceModel, V4AccountModel)
            .join(V4AccountModel, V4AccountModel.id == V4AccountBalanceModel.account_id)
            .where(V4AccountBalanceModel.owner_id == owner_id)
            .order_by(
                V4AccountBalanceModel.reference_at.desc(),
                V4AccountBalanceModel.observed_at.desc(),
                V4AccountBalanceModel.id.desc(),
            )
        )
        .all()
    )
    seen: set[tuple[str, str]] = set()
    latest: list[dict[str, Any]] = []
    for bal, acct in rows:
        key = (bal.account_id, bal.balance_type)
        if key in seen:
            continue
        seen.add(key)
        latest.append(
            {
                "id": bal.id,
                "account_id": bal.account_id,
                "account_name": acct.name,
                "account_type": acct.account_type,
                "balance_type": bal.balance_type,
                "amount": bal.amount_decimal,  # None stays null — NEVER zero!
                "currency_code": bal.currency_code,
                "reference_at": bal.reference_at,
                "availability_state": bal.availability_state,
                "freshness_state": bal.freshness_state,
                "source_namespace": bal.source_namespace,
                "observed_at": bal.observed_at,
            }
        )
    return latest


_BANK_ACCOUNT_TYPES = {"CHECKING", "SAVINGS", "CASH"}
_POSSIBLE_DUPLICATES = {"PROBABLE_DUPLICATE", "RECONNECTION_CANDIDATE"}


def _financial_activity(rows) -> tuple[dict[str, Any], int, int]:
    periods: dict[str, dict[str, dict[str, Decimal]]] = {}
    observed_count = settled_expense_count = 0
    for tx, classification, account_type in rows:
        if (
            tx.status not in {"POSTED", "PENDING"}
            or tx.status_interpretation == "OBSERVED_FUTURE_INSTALLMENT"
            or tx.reconciliation_flag in _POSSIBLE_DUPLICATES
        ):
            continue
        bank_settled = account_type in _BANK_ACCOUNT_TYPES and tx.status == "POSTED"
        card = account_type == "CREDIT_CARD"
        if not (bank_settled or card):
            continue
        month = periods.setdefault(tx.competence_month, {})
        sums = month.setdefault(tx.currency_code, {})
        amount = Decimal(tx.amount_decimal)
        nature = classification.economic_nature
        if nature == "EXPENSE" and tx.direction == "DEBIT" and amount < 0:
            sums["observed_spending"] = sums.get("observed_spending", Decimal(0)) - amount
            observed_count += 1
            settled_expense_count += int(bank_settled)
            if card and tx.status == "PENDING":
                key = "provisional_card_spending"
                sums[key] = sums.get(key, Decimal(0)) - amount
        if nature == "REFUND" and amount > 0:
            sums["observed_refunds"] = sums.get("observed_refunds", Decimal(0)) + amount
        if bank_settled and amount:
            key = "settled_inflows" if amount > 0 else "settled_outflows"
            sums[key] = sums.get(key, Decimal(0)) + abs(amount)
            if nature == "CARD_PAYMENT" and amount < 0:
                key = "settled_bill_payments"
                sums[key] = sums.get(key, Decimal(0)) - amount
    return {
        "periods": [
            {
                "month": month,
                "currencies": [
                    {"currency_code": currency, **{key: format(value, "f") for key, value in sums.items()}}
                    for currency, sums in sorted(currencies.items())
                ],
            }
            for month, currencies in sorted(periods.items(), reverse=True)
        ],
    }, observed_count, settled_expense_count


def get_owner_v4_overview(db: Session, *, owner_id: str) -> dict[str, Any]:
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
    accounts = (
        db.execute(
            select(V4AccountModel)
            .where(V4AccountModel.owner_id == owner_id, V4AccountModel.is_active.is_(True))
            .order_by(V4AccountModel.name.asc())
        )
        .scalars()
        .all()
    )
    connections = (
        db.execute(
            select(V4ConnectionModel)
            .where(V4ConnectionModel.owner_id == owner_id)
            .order_by(V4ConnectionModel.provider.asc(), V4ConnectionModel.institution_name.asc())
        )
        .scalars()
        .all()
    )
    sync_runs = (
        db.execute(
            select(V4SyncRunModel)
            .where(V4SyncRunModel.owner_id == owner_id)
            .order_by(V4SyncRunModel.started_at.desc())
        )
        .scalars()
        .all()
    )
    latest_run_by_conn: dict[str, V4SyncRunModel] = {}
    for run in sync_runs:
        latest_run_by_conn.setdefault(run.connection_id, run)

    coverages = (
        db.execute(
            select(V4ResourceCoverageModel, V4AccountModel)
            .join(V4AccountModel, V4AccountModel.id == V4ResourceCoverageModel.account_id)
            .where(V4ResourceCoverageModel.owner_id == owner_id)
            .order_by(V4ResourceCoverageModel.source_namespace.asc(), V4ResourceCoverageModel.resource_kind.asc())
        )
        .all()
    )
    tx_rows = (
        db.execute(
            select(V4TransactionModel, V4TransactionClassificationModel, V4AccountModel.account_type)
            .join(
                V4TransactionClassificationModel,
                V4TransactionClassificationModel.transaction_id == V4TransactionModel.id,
            )
            .join(V4AccountModel, V4AccountModel.id == V4TransactionModel.account_id)
            .where(V4TransactionModel.owner_id == owner_id)
        )
        .all()
    )
    inv_count = len(
        db.execute(
            select(V4InvestmentObservationModel.id).where(V4InvestmentObservationModel.owner_id == owner_id)
        )
        .scalars()
        .all()
    )
    balances = _latest_owner_balances(db, owner_id=owner_id)

    total_tx = len(tx_rows)
    needs_review_count = sum(1 for _, c, _ in tx_rows if c.needs_review)
    future_installments_count = sum(
        1 for t, _, _ in tx_rows if t.status_interpretation == "OBSERVED_FUTURE_INSTALLMENT"
    )
    financial_control, observed_expenses_count, realized_expenses_count = _financial_activity(tx_rows)
    pending_count = sum(1 for t, _, _ in tx_rows if t.status == "PENDING")
    flagged_reconciliation = sum(1 for t, _, _ in tx_rows if t.reconciliation_flag != "NONE")

    latest_probes = (
        db.execute(
            select(V4InvestmentProbeModel)
            .where(V4InvestmentProbeModel.owner_id == owner_id)
            .order_by(V4InvestmentProbeModel.probed_at.desc())
        )
        .scalars()
        .all()
    )
    latest_probe_by_conn: dict[str, V4InvestmentProbeModel] = {}
    for pr in latest_probes:
        latest_probe_by_conn.setdefault(pr.connection_id, pr)

    has_live_data = any(c.transport_mode == "LIVE_READ" for c in connections)
    has_simulated_data = any(c.transport_mode == "SIMULATED" for c in connections)
    if has_live_data:
        require_v4_ledger_mode(db, owner_id=owner_id, live=True)

    return {
        "contract": "FINANALYTICS_V4_LEDGER_OVERVIEW.v1",
        "governance": {
            "feeds_certified_balance_budget_health": False,
            "feeds_planning": False,
            "authority": "V4_OBSERVED_LIVE_READ" if has_live_data and not has_simulated_data else "V4_OBSERVED_SYNTHETIC_CORE",
            "simulated_transport_only": not has_live_data,
            "has_live_data": has_live_data,
            "has_simulated_data": has_simulated_data,
            "notice": (
                "Observações do núcleo V4 (Pluggy LIVE_READ somente leitura). "
                "Dados reais e simulados permanecem claramente identificados e isolados da V3."
                if has_live_data
                else "Observações do núcleo V4 em transporte simulado local (sem acesso à API real). "
                "Estes registros ainda não alimentam saldos consolidados, orçamento, Health ou Planejamento."
            ),
        },
        "investment_probes": [
            {
                "id": pr.id,
                "connection_id": pr.connection_id,
                "transport_mode": pr.transport_mode,
                "coverage_verdict": pr.coverage_verdict,
                "resources_endpoint_state": pr.resources_endpoint_state,
                "http_calls_used": pr.http_calls_used,
                "probed_at": pr.probed_at,
                "summary": json.loads(pr.summary_json or "{}"),
            }
            for pr in latest_probe_by_conn.values()
        ],
        "financial_control": financial_control,
        "summary": {
            "observed_expenses_count": observed_expenses_count,
            "accounts_count": len(accounts),
            "connections_count": len(connections),
            "transactions_count": total_tx,
            "needs_review_count": needs_review_count,
            "classified_count": total_tx - needs_review_count,
            "pending_count": pending_count,
            "future_installments_count": future_installments_count,
            "realized_expenses_count": realized_expenses_count,
            "reconciliation_candidates_count": flagged_reconciliation,
            "investments_count": inv_count,
        },
        "accounts": [
            {
                "id": a.id,
                "name": a.name,
                "account_type": a.account_type,
                "currency_code": a.currency_code,
                "institution_name": a.institution_name,
            }
            for a in accounts
        ],
        "balances": balances,
        "connections": [
            {
                "id": c.id,
                "provider": c.provider,
                "external_item_id": c.external_item_id,
                "institution_name": c.institution_name,
                "connector_kind": c.connector_kind,
                "transport_mode": c.transport_mode,
                "consent_state": c.consent_state,
                "authorized_resources": json.loads(c.authorized_resources_json or "[]"),
                "last_synced_at": c.last_synced_at,
                "last_sync_status": latest_run_by_conn[c.id].status if c.id in latest_run_by_conn else None,
            }
            for c in connections
        ],
        "coverage": [
            {
                "id": cov.id,
                "account_id": cov.account_id,
                "account_name": acct.name,
                "source_namespace": cov.source_namespace,
                "resource_kind": cov.resource_kind,
                "coverage_state": cov.coverage_state,
                "freshness_state": cov.freshness_state,
                "period_start": cov.period_start,
                "period_end": cov.period_end,
                "record_count": cov.record_count,
                "reason_code": cov.reason_code,
                "limitations": json.loads(cov.limitations_json or "[]"),
            }
            for cov, acct in coverages
        ],
    }


def list_owner_v4_transactions(
    db: Session,
    *,
    owner_id: str,
    status: str | None = None,
    review_state: str | None = None,
    account_id: str | None = None,
    source_namespace: str | None = None,
    account_type: str | None = None,
    installments_only: bool = False,
) -> dict[str, Any]:
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
    cat_map = {
        c.id: c.display_name
        for c in db.execute(
            select(V4CategoryModel).where(
                (V4CategoryModel.owner_id.is_(None)) | (V4CategoryModel.owner_id == owner_id)
            )
        )
        .scalars()
        .all()
    }
    stmt = (
        select(V4TransactionModel, V4TransactionClassificationModel, V4AccountModel, V4ObservationModel.raw_payload_json)
        .join(
            V4TransactionClassificationModel,
            V4TransactionClassificationModel.transaction_id == V4TransactionModel.id,
        )
        .join(V4AccountModel, V4AccountModel.id == V4TransactionModel.account_id)
        .join(V4ObservationModel, V4ObservationModel.id == V4TransactionModel.latest_observation_id)
        .where(V4TransactionModel.owner_id == owner_id)
        .order_by(V4TransactionModel.occurred_on.desc(), V4TransactionModel.id.asc())
    )
    if status and status.upper() in {"POSTED", "PENDING", "CANCELLED", "UNKNOWN"}:
        stmt = stmt.where(V4TransactionModel.status == status.upper())
    if review_state and review_state.upper() == "NEEDS_REVIEW":
        stmt = stmt.where(V4TransactionClassificationModel.needs_review.is_(True))
    elif review_state and review_state.upper() == "CLASSIFIED":
        stmt = stmt.where(V4TransactionClassificationModel.needs_review.is_(False))
    if account_id:
        stmt = stmt.where(V4TransactionModel.account_id == account_id)
    if source_namespace:
        stmt = stmt.where(V4TransactionModel.source_namespace == source_namespace.upper())
    if account_type and account_type.upper() in {"CHECKING", "SAVINGS", "CREDIT_CARD", "INVESTMENT", "CASH"}:
        stmt = stmt.where(V4AccountModel.account_type == account_type.upper())
    if installments_only:
        stmt = stmt.where(V4TransactionModel.status_interpretation == "OBSERVED_FUTURE_INSTALLMENT")

    rows = db.execute(stmt).all()
    items = [
        {
            "id": tx.id,
            "account_id": tx.account_id,
            "account_name": acct.name,
            "account_type": acct.account_type,
            "source_namespace": tx.source_namespace,
            "external_record_id": tx.external_record_id,
            "provider_id": tx.provider_id,
            "occurred_on": tx.occurred_on,
            "purchase_date": tx.purchase_date,
            "official_due_date": tx.official_due_date,
            "bill_forecast_date": pluggy_bill_forecast_date(json.loads(raw_json)),
            "billing_state": (
                "LINKED_TO_BILL" if tx.bill_external_id else
                "PENDING_CONSOLIDATION" if tx.status == "PENDING" else "BILL_NOT_CONFIRMED"
            ) if acct.account_type == "CREDIT_CARD" and tx.status in {"PENDING", "POSTED"} else None,
            "competence_month": tx.competence_month,
            "amount": tx.amount_decimal,
            "currency_code": tx.currency_code,
            "direction": tx.direction,
            "status": tx.status,
            "raw_status": tx.raw_status,
            "status_interpretation": tx.status_interpretation,
            "raw_description": tx.raw_description,
            "merchant_name": tx.merchant_name,
            "raw_provider_category_id": tx.raw_provider_category_id,
            "raw_provider_category_name": tx.raw_provider_category_name,
            "installment_number": tx.installment_number,
            "total_installments": tx.total_installments,
            "bill_external_id": tx.bill_external_id,
            "reconciliation_flag": tx.reconciliation_flag,
            "reconciliation_peer_id": tx.reconciliation_peer_id,
            "revision": tx.revision,
            "classification": {
                "economic_nature": cls.economic_nature,
                "category_id": cls.category_id,
                "category_name": cat_map.get(cls.category_id) if cls.category_id else None,
                "classification_source": cls.classification_source,
                "confidence": cls.confidence_decimal,
                "needs_review": cls.needs_review,
                "reason_code": cls.reason_code,
                "decision_revision": cls.decision_revision,
            },
        }
        for tx, cls, acct, raw_json in rows
    ]
    return {"contract": "FINANALYTICS_V4_TRANSACTIONS.v1", "items": items, "total": len(items)}


def list_owner_v4_categories(db: Session, *, owner_id: str) -> list[dict[str, Any]]:
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
    rows = (
        db.execute(
            select(V4CategoryModel)
            .where(
                V4CategoryModel.archived.is_(False),
                (V4CategoryModel.owner_id.is_(None)) | (V4CategoryModel.owner_id == owner_id),
            )
            .order_by(V4CategoryModel.display_name.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": c.id,
            "slug": c.slug,
            "display_name": c.display_name,
            "default_economic_nature": c.default_economic_nature,
            "is_system": c.is_system,
        }
        for c in rows
    ]


def list_owner_v4_investments(db: Session, *, owner_id: str) -> dict[str, Any]:
    ensure_v4_schema_ready(db)
    require_v4_owner_authorization(db, owner_id=owner_id, capability="read")
    rows = (
        db.execute(
            select(V4InvestmentObservationModel, V4AccountModel)
            .join(V4AccountModel, V4AccountModel.id == V4InvestmentObservationModel.account_id)
            .where(V4InvestmentObservationModel.owner_id == owner_id)
            .order_by(V4InvestmentObservationModel.instrument_name.asc())
        )
        .all()
    )
    items = [
        {
            "id": inv.id,
            "account_id": inv.account_id,
            "account_name": acct.name,
            "source_namespace": inv.source_namespace,
            "instrument_code": inv.instrument_code,
            "instrument_name": inv.instrument_name,
            "asset_class": inv.asset_class,
            "quantity": inv.quantity_decimal,
            "unit_value": inv.unit_value_decimal,
            "balance": inv.balance_decimal,
            "amount_original": inv.amount_original_decimal,
            "average_price": inv.average_price_decimal,
            "cost_basis_status": inv.cost_basis_status,
            "currency_code": inv.currency_code,
            "as_of_date": inv.as_of_date,
        }
        for inv, acct in rows
    ]
    return {"contract": "FINANALYTICS_V4_INVESTMENTS.v1", "items": items, "total": len(items)}
