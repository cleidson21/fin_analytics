"""Owner-scoped patrimonial evidence and deterministic composition."""
from datetime import date, datetime, timezone
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.application.exceptions.planning_portfolio_source_error import PlanningPortfolioSourceError
from backend.application.services.local_ledger_scope import LedgerScopeDenied, resolve_scope
from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
from backend.core.config import settings
from backend.domains.patrimonial.historical_fx import HistoricalPatrimonialFX


class RegistryError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


def registry_available(db: Session) -> bool:
    return db.execute(text("""
        SELECT count(*) FROM sqlite_schema WHERE type = 'table'
        AND name IN ('patrimonial_subjects','patrimonial_observations','patrimonial_coverage')
    """)).scalar_one() == 3


def format_money(value: Decimal | None) -> str | None:
    return None if value is None else format(value, ".2f")


def observed_portfolios(db: Session, owner: UUID):
    try:
        facts = PlanningPortfolioSourceResolver().history(db, owner, date.today())
    except PlanningPortfolioSourceError:
        facts = ()
    return {fact.as_of.reference_month: fact for fact in facts}


def portfolio_payload(fact):
    if fact is None:
        return None
    return {
        "amount": format_money(fact.amount),
        "currency": "BRL",
        "reference_month": fact.as_of.reference_month,
        "source": fact.provenance.source_type,
    }


def _fingerprint(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _clock() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _money(row) -> Decimal:
    return Decimal(row["minor_units"]).scaleb(-2)


def _sum_known(values):
    return sum(values, Decimal("0")) if values else None


class PatrimonialRegister:
    def __init__(self, db: Session, owner: UUID):
        self.db = db
        self.owner = owner
        self.key = owner.hex
        self.fx = HistoricalPatrimonialFX(db)

    def _conversion(self, row):
        native = _money(row) if row["minor_units"] is not None else None
        return self.fx.convert(native, row["currency"], row["reference_date"])

    def _rows(self, statement, **params):
        return [dict(row) for row in self.db.execute(text(statement), {"owner": self.key, **params}).mappings()]

    def _insert(self, statement, **params):
        self.db.execute(text(statement), {"owner": self.key, "recorded_at": _clock(), **params})

    def certified_accounts(self):
        if not settings.LOCAL_LEDGER_ENABLED or settings.ENVIRONMENT != "development":
            return []
        try:
            cert = resolve_scope(self.db, self.owner, "read")
        except (LedgerScopeDenied, OSError):
            return []
        keys = {(row.provider, row.external_id) for row in cert.accounts}
        aliases = {
            review.external_id for review in cert.account_collision_confirmations
            if review.relationship == "SAME_FINANCIAL_ACCOUNT"
        }
        return [
            {**row, "same_financial_account": row["external_id"] in aliases}
            for row in self._rows("SELECT provider, external_id, name, type FROM accounts ORDER BY name")
            if (row["provider"], row["external_id"]) in keys
            and row["type"] in {"BANK", "INVESTMENT", "CREDIT", "LOAN"}
        ]

    def subjects(self):
        return self._rows("""
            SELECT id, kind, label, account_provider, account_external_id, starts_on, recorded_at
            FROM patrimonial_subjects WHERE owner_id=:owner ORDER BY kind, label, id
        """)

    def create_subject(self, kind, label, account, starts_on):
        provider = external_id = None
        if account is not None:
            provider, external_id = account
            kinds = {"BANK": "CASH", "INVESTMENT": "INVESTMENT", "CREDIT": "LIABILITY", "LOAN": "LIABILITY"}
            reviewed = next((
                row for row in self.certified_accounts()
                if (row["provider"], row["external_id"]) == account and kinds[row["type"]] == kind
            ), None)
            if reviewed is None:
                raise RegistryError(403, "ACCOUNT_NOT_CERTIFIED_FOR_COMPONENT")
            if reviewed["same_financial_account"] and any(
                row["account_external_id"] == external_id for row in self.subjects()
            ):
                raise RegistryError(409, "PATRIMONIAL_CONFLICT")

        subject_id = uuid4().hex
        self._insert("""
            INSERT INTO patrimonial_subjects
            (owner_id, id, kind, label, label_key, account_provider, account_external_id, starts_on, recorded_at)
            VALUES (:owner, :id, :kind, :label, :label_key, :provider, :external_id, :starts_on, :recorded_at)
        """, id=subject_id, kind=kind, label=label, label_key=" ".join(label.casefold().split()),
            provider=provider, external_id=external_id, starts_on=starts_on.isoformat())
        return subject_id

    def observations(self, start: str, end: str):
        return self._rows("""
            SELECT o.subject_id, o.reference_date, o.revision, o.minor_units, o.currency,
                   o.reconciliation, o.portfolio_scope, o.evidence_reference, o.recorded_at,
                   s.kind, s.label, s.account_provider, s.account_external_id
            FROM patrimonial_observations o JOIN patrimonial_subjects s
            ON s.owner_id=o.owner_id AND s.id=o.subject_id
            WHERE o.owner_id=:owner AND o.reference_date BETWEEN :start AND :end
            ORDER BY o.reference_date DESC, o.subject_id, o.revision DESC
        """, start=start, end=end)

    def declarations(self, start: str, end: str):
        evidence_column = "fx_evidence_json" if self.fx.storage_ready else "NULL AS fx_evidence_json"
        return self._rows(f"""
            SELECT reference_date, revision, asset_fingerprint, liability_fingerprint,
                   portfolio_evidence_reference, recorded_at, {evidence_column}
            FROM patrimonial_coverage
            WHERE owner_id=:owner AND reference_date BETWEEN :start AND :end
            ORDER BY reference_date DESC, revision DESC
        """, start=start, end=end)

    @staticmethod
    def _latest(rows, *keys):
        latest = {}
        for row in rows:
            latest.setdefault(tuple(row[key] for key in keys), row)
        return list(latest.values())

    def append_observation(self, subject_id, day, expected_revision, amount, currency, reconciliation, evidence):
        subject = next((item for item in self.subjects() if item["id"] == subject_id), None)
        if subject is None:
            raise RegistryError(404, "SUBJECT_NOT_FOUND")
        if subject["account_provider"] is not None and not any(
            (row["provider"], row["external_id"]) == (subject["account_provider"], subject["account_external_id"])
            for row in self.certified_accounts()
        ):
            raise RegistryError(403, "ACCOUNT_NOT_CERTIFIED_FOR_COMPONENT")
        key = day.isoformat()
        if key < subject["starts_on"]:
            raise RegistryError(422, "BEFORE_COMPONENT_START")
        previous = self._rows("""
            SELECT revision, minor_units FROM patrimonial_observations
            WHERE owner_id=:owner AND subject_id=:subject AND reference_date=:date
            ORDER BY revision DESC LIMIT 1
        """, subject=subject_id, date=key)
        revision = previous[0]["revision"] if previous else 0
        if revision != expected_revision:
            raise RegistryError(409, "PATRIMONIAL_REVISION_CONFLICT")
        if amount is None and (not previous or previous[0]["minor_units"] is None):
            raise RegistryError(422, "NO_OBSERVATION_TO_INVALIDATE")

        portfolio_scope = None
        if amount is not None:
            if (subject["kind"] == "LIABILITY") != (reconciliation == "LIABILITY"):
                raise RegistryError(422, "INVALID_RECONCILIATION")
            if reconciliation in {"OUTSIDE", "INCLUDED"}:
                fact = observed_portfolios(self.db, self.owner).get(key[:7])
                if fact is None:
                    raise RegistryError(422, "MYPROFIT_MONTH_NOT_AVAILABLE")
                portfolio_scope = fact.provenance.account_id

        self._insert("""
            INSERT INTO patrimonial_observations
            (owner_id, subject_id, reference_date, revision, minor_units, currency,
             reconciliation, portfolio_scope, evidence_reference, recorded_at)
            VALUES (:owner, :subject, :date, :revision, :units, :currency,
                    :reconciliation, :portfolio_scope, :evidence, :recorded_at)
        """, subject=subject_id, date=key, revision=revision + 1,
            units=int(amount.scaleb(2)) if amount is not None else None,
            currency=currency, reconciliation=reconciliation, portfolio_scope=portfolio_scope, evidence=evidence)
        return revision + 1

    def _groups(self, rows, fact, certified, expected):
        scope = fact.provenance.account_id if fact else None
        assets = [row for row in rows if row["kind"] != "LIABILITY"]
        liabilities = [row for row in rows if row["kind"] == "LIABILITY"]
        aliases = Counter(
            row["account_external_id"] for row in rows
            if row["minor_units"] is not None and certified.get((row["account_provider"], row["account_external_id"]))
        )

        def eligible(row):
            pair = (row["account_provider"], row["account_external_id"])
            return row["minor_units"] is not None and (
                pair[0] is None or (pair in certified and aliases[pair[1]] <= 1)
            )

        conversions = {row["subject_id"]: self._conversion(row) for row in rows}
        def valued(row):
            return eligible(row) and conversions[row["subject_id"]].amount is not None

        outside = [r for r in assets if valued(r) and r["reconciliation"] == "OUTSIDE" and r["portfolio_scope"] == scope]
        included = [r for r in assets if eligible(r) and r["reconciliation"] == "INCLUDED" and r["portfolio_scope"] == scope]
        debts = [r for r in liabilities if valued(r)]

        def confirmed_version(row):
            identity = [row["subject_id"], row["revision"]]
            quote = conversions[row["subject_id"]].quote
            if quote is not None and row["reconciliation"] != "INCLUDED":
                identity.append(quote.event_id)
            return identity
        asset_digest = liability_digest = None
        asset_ids = {row["id"] for row in expected if row["kind"] != "LIABILITY"}
        liability_ids = {row["id"] for row in expected if row["kind"] == "LIABILITY"}
        if fact is not None and {row["subject_id"] for row in outside + included} == asset_ids:
            asset_digest = _fingerprint([
                format_money(fact.amount), scope, fact.as_of.reference_month, fact.provenance.run_id,
                str(fact.provenance.updated_at), [confirmed_version(r) for r in assets],
            ])
        if {row["subject_id"] for row in debts} == liability_ids:
            liability_digest = _fingerprint([confirmed_version(r) for r in liabilities])
        return outside, debts, asset_digest, liability_digest, conversions

    def _certified_keys(self):
        return {
            (row["provider"], row["external_id"]): row["same_financial_account"]
            for row in self.certified_accounts()
        }

    def declare_coverage(self, day, expected_revision, assets_complete, liabilities_complete, portfolio_evidence):
        key = day.isoformat()
        previous = self.declarations(key, key)
        revision = previous[0]["revision"] if previous else 0
        if revision != expected_revision:
            raise RegistryError(409, "PATRIMONIAL_REVISION_CONFLICT")
        fact = observed_portfolios(self.db, self.owner).get(key[:7])
        rows = self._latest(self.observations(key, key), "subject_id")
        certified = self._certified_keys()
        expected = [row for row in self.subjects() if row["starts_on"] <= key]
        outside, debts, asset_digest, liability_digest, conversions = self._groups(rows, fact, certified, expected)
        if (assets_complete and asset_digest is None) or (liabilities_complete and liability_digest is None):
            raise RegistryError(422, "PATRIMONIAL_COVERAGE_INCOMPLETE")
        valued = (outside if assets_complete else []) + (debts if liabilities_complete else [])
        fx_evidence = [
            {
                "subject_id": row["subject_id"], "revision": row["revision"],
                "reference_date": key, "currency": row["currency"], "amount": format_money(_money(row)),
                **conversions[row["subject_id"]].payload(key),
            }
            for row in valued if conversions[row["subject_id"]].quote is not None
        ]
        if fx_evidence and not self.fx.storage_ready:
            raise RegistryError(503, "FX_SCHEMA_PENDING")
        fx_column, fx_value = (", fx_evidence_json", ", :fx") if fx_evidence else ("", "")
        self._insert(f"""
            INSERT INTO patrimonial_coverage
            (owner_id, reference_date, revision, asset_fingerprint, liability_fingerprint,
             portfolio_evidence_reference, recorded_at{fx_column})
            VALUES (:owner, :date, :revision, :assets, :liabilities, :evidence, :recorded_at{fx_value})
        """, date=key, revision=revision + 1, assets=asset_digest if assets_complete else None,
            liabilities=liability_digest if liabilities_complete else None, evidence=portfolio_evidence,
            fx=json.dumps(fx_evidence) if fx_evidence else None)
        return revision + 1

    def components(self, day, rows, coverage, exact_fact, displayed_fact, certified, subjects):
        expected = [row for row in subjects if day is not None and row["starts_on"] <= day]
        outside, debts, assets, liabilities, conversions = self._groups(rows, exact_fact, certified, expected)
        cash = [r for r in outside if r["kind"] == "CASH"]
        assets_complete = bool(assets and coverage and coverage["asset_fingerprint"] == assets)
        liabilities_complete = bool(liabilities and coverage and coverage["liability_fingerprint"] == liabilities)
        recognized = (_sum_known([conversions[row["subject_id"]].amount for row in debts])
                      if debts else Decimal("0.00") if liabilities_complete else None)
        gross = exact_fact.amount + sum((conversions[row["subject_id"]].amount for row in outside), Decimal(0)) if assets_complete else None
        net = gross - recognized if gross is not None and liabilities_complete else None
        reasons = []
        if exact_fact is None:
            reasons.append("NO_MYPROFIT_SAME_MONTH")
        if not assets_complete:
            reasons.append("ASSET_COVERAGE_UNCONFIRMED")
        if not liabilities_complete:
            reasons.append("LIABILITY_COVERAGE_UNCONFIRMED")
        reasons += sorted({
            conversions[row["subject_id"]].reason for row in rows
            if row["reconciliation"] != "INCLUDED" and conversions[row["subject_id"]].reason
        })
        return {
            "coverage": "COMPLETE" if net is not None else "PARTIAL" if displayed_fact is not None or rows else "UNAVAILABLE",
            "reference_date": day,
            "investment_portfolio": portfolio_payload(displayed_fact),
            "bank_availability": format_money(_sum_known([conversions[row["subject_id"]].amount for row in cash])),
            "recognized_liabilities": format_money(recognized),
            "gross_wealth": format_money(gross),
            "net_wealth": format_money(net),
            "assets_confirmed": assets_complete,
            "liabilities_confirmed": liabilities_complete,
            "reasons": reasons,
        }

    def series(self, start: str, end: str, months, portfolio_facts, fallback=False):
        latest_rows = self._latest(self.observations(start, end), "reference_date", "subject_id")
        coverage_rows = self._latest(self.declarations(start, end), "reference_date")
        certified = self._certified_keys()
        subjects = self.subjects()
        rows_by_day = {}
        for row in latest_rows:
            rows_by_day.setdefault(row["reference_date"], []).append(row)
        coverage_by_day = {row["reference_date"]: row for row in coverage_rows}
        days_by_month = {}
        for day in sorted(set(rows_by_day) | set(coverage_by_day)):
            days_by_month[day[:7]] = day

        result = []
        for month in months:
            day = days_by_month.get(month)
            fact = portfolio_facts.get(month)
            displayed = fact
            if displayed is None and fallback:
                displayed = next((portfolio_facts[k] for k in reversed(portfolio_facts) if k < month), None)
            result.append({
                "month": month,
                **self.components(day, rows_by_day.get(day, []), coverage_by_day.get(day), fact, displayed, certified, subjects),
            })
        return result

    def register_month(self, month, start, end, day=None):
        seen = set()
        observations = []
        for row in self.observations(start, end):
            key = (row["subject_id"], row["reference_date"])
            observations.append({
                "subject_id": row["subject_id"], "label": row["label"], "kind": row["kind"],
                "reference_date": row["reference_date"], "revision": row["revision"], "current": key not in seen,
                "amount": format_money(_money(row)) if row["minor_units"] is not None else None,
                "currency": row["currency"], "reconciliation": row["reconciliation"],
                "evidence_reference": row["evidence_reference"], "recorded_at": row["recorded_at"],
                "source": "MANUAL", **self._conversion(row).payload(row["reference_date"]),
            })
            seen.add(key)

        declarations = [{
            "reference_date": row["reference_date"], "revision": row["revision"],
            "assets_declared": row["asset_fingerprint"] is not None,
            "liabilities_declared": row["liability_fingerprint"] is not None,
            "portfolio_evidence_reference": row["portfolio_evidence_reference"],
            "recorded_at": row["recorded_at"],
            "fx_evidence": json.loads(row["fx_evidence_json"]) if row["fx_evidence_json"] else [],
        } for row in self.declarations(start, end)]
        facts = observed_portfolios(self.db, self.owner)
        return {
            "available": True,
            "subjects": self.subjects(),
            "certified_accounts": self.certified_accounts(),
            "observations": observations,
            "declarations": declarations,
            "composition": self.series(day or start, day or end, [month], facts, fallback=True)[0],
        }
