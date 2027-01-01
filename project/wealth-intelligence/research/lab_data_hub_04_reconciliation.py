"""Synthetic, read-only Data Hub 04 reconciliation proposal lab.

Stdlib only. No backend import, database, network, credentials, or financial write.
Run: python project/wealth-intelligence/research/lab_data_hub_04_reconciliation.py --test
     python project/wealth-intelligence/research/lab_data_hub_04_reconciliation.py --json
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
import re
import unittest


@dataclass(frozen=True)
class Observation:
    ref: str  # local synthetic evidence reference, not a provider identifier
    owner: str
    source: str
    institution: str
    source_account: str
    canonical_account: str
    source_id: str | None
    occurred_on: date
    amount: Decimal  # signed, in the declared currency
    currency: str
    description: str
    role: str = "ORDINARY"
    status: str = "POSTED"
    source_reversal_of: str | None = None

    def __post_init__(self) -> None:
        if not self.ref or not self.owner or not self.source or not self.canonical_account:
            raise ValueError("Missing scoped identity")
        if not self.institution or not self.source_account:
            raise ValueError("Missing source account identity")
        if not self.amount.is_finite() or self.amount == 0:
            raise ValueError("Invalid exact amount")
        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ValueError("Invalid declared currency")
        if self.status not in {"POSTED", "PENDING"}:
            raise ValueError("Unsupported status")

    @property
    def source_key(self) -> tuple[str, str, str, str, str] | None:
        if not self.source_id:
            return None
        return (self.owner, self.source, self.institution, self.source_account, self.source_id)

    @property
    def economic_signature(self) -> tuple:
        return (self.owner, self.canonical_account, self.occurred_on, self.amount,
                self.currency, self.status, self.description, self.role, self.source_reversal_of)


@dataclass(frozen=True)
class Coverage:
    owner: str
    source: str
    account: str
    currency: str
    start: date
    end: date
    complete: bool

    def covers(self, row: Observation) -> bool:
        return (self.complete and self.owner == row.owner and self.account == row.canonical_account
                and self.currency == row.currency and self.start <= row.occurred_on <= self.end)


@dataclass(frozen=True)
class Attestation:
    left_ref: str
    right_ref: str
    decision_id: str  # pre-existing reviewed evidence; this lab never creates it


def _description(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().casefold())


def _proposal(kind: str, refs: tuple[str, ...], reasons: tuple[str, ...]) -> dict:
    identity = json.dumps([kind, sorted(refs), sorted(reasons)], separators=(",", ":"))
    return {
        "proposal_id": sha256(identity.encode()).hexdigest()[:20],
        "kind": kind,
        "evidence_refs": sorted(refs),
        "reason_codes": sorted(reasons),
        "financial_writes": 0,
        "certified_balance_delta": None,
        "budget_delta": None,
        "health_delta": None,
        "decision": "REVIEW_REQUIRED",
    }


def propose(
    rows: list[Observation], coverage: list[Coverage], attestations: list[Attestation] = (),
) -> dict:
    """Produce bounded candidate proposals. Similarity never establishes ownership or fact identity."""
    if len({r.ref for r in rows}) != len(rows):
        raise ValueError("Repeated local evidence reference")
    by_ref = {r.ref: r for r in rows}
    grouped: dict[tuple, list[Observation]] = defaultdict(list)
    for row in rows:
        if row.source_key:
            grouped[row.source_key].append(row)

    proposals: list[dict] = []
    suppressed: set[str] = set()
    for group in grouped.values():
        if len(group) < 2:
            continue
        refs = tuple(r.ref for r in group)
        if len({r.economic_signature for r in group}) == 1:
            proposals.append(_proposal("SAME_SOURCE_REPEAT", refs, ("SAME_COMPOSITE_ID_AND_FACT",)))
            suppressed.update(r.ref for r in group[1:])
        else:
            without_status = {
                (r.owner, r.canonical_account, r.occurred_on, r.amount, r.currency,
                 r.description, r.role, r.source_reversal_of) for r in group
            }
            transition = (len(without_status) == 1
                          and {r.status for r in group} == {"PENDING", "POSTED"})
            proposals.append(_proposal(
                "SOURCE_STATUS_TRANSITION_REVIEW" if transition else "IDENTITY_DIVERGENCE",
                refs, ("PENDING_TO_POSTED_REQUIRES_SOURCE_VERSION_REVIEW" if transition
                       else "SAME_COMPOSITE_ID_FACT_CHANGED",),
            ))
            suppressed.update(refs)

    usable = [r for r in rows if r.ref not in suppressed]
    usable_refs = {r.ref for r in usable}
    attested_pairs: set[frozenset[str]] = set()
    paired: set[str] = set()
    for attestation in attestations:
        if not attestation.decision_id or attestation.left_ref not in by_ref or attestation.right_ref not in by_ref:
            raise ValueError("Unverifiable attestation")
        a, b = by_ref[attestation.left_ref], by_ref[attestation.right_ref]
        if a.ref not in usable_refs or b.ref not in usable_refs or a.owner != b.owner or a.source == b.source:
            raise ValueError("Attestation crosses owner, source, or divergent identity")
        pair = frozenset((a.ref, b.ref))
        if len(pair) != 2 or pair in attested_pairs:
            raise ValueError("Repeated attested pair")
        attested_pairs.add(pair)
        paired.update((a.ref, b.ref))
        consistent = (a.canonical_account == b.canonical_account and a.occurred_on == b.occurred_on
                      and a.amount == b.amount and a.currency == b.currency
                      and a.status == b.status == "POSTED")
        proposals.append(_proposal(
            "REVIEWED_LINK_CONSISTENT_CANDIDATE" if consistent else "REVIEWED_LINK_DIVERGENT_CANDIDATE",
            (a.ref, b.ref), ("PRIOR_REVIEW_DECISION:" + attestation.decision_id,),
        ))

    candidate_degree: Counter[str] = Counter()
    # Exact blocking on owner/account/currency/date avoids a Cartesian product.
    blocks: dict[tuple, list[Observation]] = defaultdict(list)
    for row in usable:
        blocks[(row.owner, row.canonical_account, row.currency, row.occurred_on)].append(row)
    compared = 0
    for block in blocks.values():
        for i, a in enumerate(block):
            for b in block[i + 1:]:
                if a.source == b.source or frozenset((a.ref, b.ref)) in attested_pairs:
                    continue
                if a.status != "POSTED" or b.status != "POSTED":
                    continue
                compared += 1
                if a.amount == b.amount:
                    reasons = ["SAME_ACCOUNT_DATE_AMOUNT_CURRENCY", "CROSS_SOURCE_ID_UNPROVEN"]
                    if _description(a.description) != _description(b.description):
                        reasons.append("DESCRIPTION_DIFFERS")
                    proposals.append(_proposal("PROBABLE_DUPLICATE", (a.ref, b.ref), tuple(reasons)))
                elif _description(a.description) == _description(b.description):
                    proposals.append(_proposal("AMOUNT_DIVERGENCE_CANDIDATE", (a.ref, b.ref),
                                               ("SAME_ACCOUNT_DATE_DESCRIPTION", "AMOUNT_DIFFERS")))
                else:
                    continue
                paired.update((a.ref, b.ref))
                candidate_degree.update((a.ref, b.ref))

    # Opposite signs on different accounts are a relationship proposal, not deduplication.
    special_roles = (("TRANSFER_OUT", "TRANSFER_IN", "TRANSFER_PAIR_CANDIDATE"),
                     ("CARD_PAYMENT", "CARD_CREDIT", "CARD_SETTLEMENT_CANDIDATE"))
    relationship_index: dict[tuple, list[Observation]] = defaultdict(list)
    for row in usable:
        relationship_index[(row.owner, row.role, row.occurred_on, row.currency, row.amount)].append(row)
    relationship_compared = 0
    for left_role, right_role, kind in special_roles:
        for a in usable:
            if a.role != left_role or a.status != "POSTED":
                continue
            for b in relationship_index[(a.owner, right_role, a.occurred_on,
                                         a.currency, -a.amount)]:
                relationship_compared += 1
                if b.canonical_account != a.canonical_account and b.status == "POSTED":
                    proposals.append(_proposal(kind, (a.ref, b.ref),
                                               ("OPPOSITE_SIGN_DIFFERENT_ACCOUNT", "RELATION_UNPROVEN")))
                    paired.update((a.ref, b.ref))

    for reversal in usable:
        if reversal.role != "REVERSAL" or not reversal.source_reversal_of:
            continue
        original = by_ref.get(reversal.source_reversal_of)
        if (original and original.ref in usable_refs and original.owner == reversal.owner
                and original.canonical_account == reversal.canonical_account
                and original.currency == reversal.currency and original.amount == -reversal.amount
                and original.occurred_on <= reversal.occurred_on):
            proposals.append(_proposal("REVERSAL_PAIR_CANDIDATE", (original.ref, reversal.ref),
                                       ("SOURCE_REVERSAL_REFERENCE", "BOTH_POSTINGS_REMAIN_DISTINCT")))
            paired.update((original.ref, reversal.ref))

    for row in usable:
        if row.ref in paired:
            continue
        alternative_complete = sorted({c.source for c in coverage if c.source != row.source and c.covers(row)})
        kind = "SOURCE_GAP_CANDIDATE" if alternative_complete else "UNMATCHED_COVERAGE_UNVERIFIED"
        reasons = ("OTHER_SOURCE_DECLARED_COMPLETE:" + ",".join(alternative_complete),) if alternative_complete else (
            "NO_COMPARABLE_COMPLETE_COVERAGE",)
        proposals.append(_proposal(kind, (row.ref,), reasons))

    for row in usable:
        if candidate_degree[row.ref] > 1:
            proposals.append(_proposal("MULTIPLE_CANDIDATES", (row.ref,),
                                       ("ONE_TO_MANY_CANDIDATES", "NO_AUTOMATIC_PAIR_SELECTION")))

    proposals.sort(key=lambda p: (p["kind"], p["evidence_refs"], p["proposal_id"]))
    naive_cross_source = sum(
        a.source != b.source and a.status == b.status == "POSTED"
        and frozenset((a.ref, b.ref)) not in attested_pairs
        for i, a in enumerate(usable) for b in usable[i + 1:]
    )
    return {
        "contract": "DATA_HUB_04_LAB_PROPOSALS.v1",
        "input_count": len(rows),
        "naive_pair_count": len(rows) * (len(rows) - 1) // 2,
        "naive_cross_source_comparisons": naive_cross_source,
        "blocked_cross_source_comparisons": compared,
        "relationship_candidate_comparisons": relationship_compared,
        "total_candidate_comparisons": compared + relationship_compared,
        "proposal_counts": dict(sorted(Counter(p["kind"] for p in proposals).items())),
        "proposals": proposals,
        "financial_writes": 0,
    }


def fixture() -> tuple[list[Observation], list[Coverage], list[Attestation]]:
    """Every label, account, amount and identifier below is synthetic."""
    d = date(2026, 1, 15)
    def r(ref, source, account, source_id, amount, description, *, role="ORDINARY",
          source_account=None, currency="BRL", occurred_on=d, reversal_of=None):
        return Observation(ref, "owner-demo", source, "bank-demo", source_account or account,
                           account, source_id, occurred_on, Decimal(amount), currency,
                           description, role, source_reversal_of=reversal_of)
    rows = [
        r("p-grocery", "PIERRE", "checking", "p1", "-50.00", "Mercado Central"),
        r("o-grocery", "OFX", "checking", "o1", "-50.00", "Compra débito loja 7"),
        r("c-grocery", "CSV", "checking", "c1", "-50.00", "Mercado Central"),
        r("o-repeat", "OFX", "checking", "o1", "-50.00", "Compra débito loja 7"),
        r("o-conflict", "OFX", "checking", "o2", "-20.00", "Café"),
        r("o-conflict-revised", "OFX", "checking", "o2", "-21.00", "Café"),
        r("p-transfer", "PIERRE", "checking", "p2", "-200.00", "Transferência", role="TRANSFER_OUT"),
        r("o-transfer", "OFX", "savings", "o3", "200.00", "Crédito", role="TRANSFER_IN"),
        r("p-bill", "PIERRE", "checking", "p3", "-300.00", "Pagamento fatura", role="CARD_PAYMENT"),
        r("pluggy-bill", "PLUGGY", "card", "pg1", "300.00", "Crédito fatura", role="CARD_CREDIT"),
        r("pluggy-purchase", "PLUGGY", "card", "pg2", "-30.00", "Compra cartão", role="CARD_PURCHASE"),
        r("o-reversal", "OFX", "checking", "o4", "50.00", "Estorno", role="REVERSAL",
          occurred_on=date(2026, 1, 16), reversal_of="o-grocery"),
        r("c-income", "CSV", "checking", "c2", "100.00", "Crédito isolado"),
        r("p-fee", "PIERRE", "checking", "p4", "-12.00", "Tarifa antiga"),
        r("o-fee", "OFX", "checking", "o5", "-13.00", "Tarifa antiga"),
        r("o-other-account", "OFX", "other-checking", "o6", "-50.00", "Mercado Central"),
        r("o-usd", "OFX", "checking", "o7", "-50.00", "Mercado Central", currency="USD"),
        r("c-no-id", "CSV", "checking", None, "-9.00", "Sem FITID"),
    ]
    coverage = [Coverage("owner-demo", "PIERRE", "checking", "BRL",
                         date(2026, 1, 1), date(2026, 1, 31), True)]
    attestations = [Attestation("p-grocery", "o-grocery", "decision-synthetic-1")]
    return rows, coverage, attestations


class LabTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rows, self.coverage, self.attestations = fixture()
        self.result = propose(self.rows, self.coverage, self.attestations)

    def test_attested_pair_only_from_prior_decision(self) -> None:
        pair = [p for p in self.result["proposals"]
                if p["kind"] == "REVIEWED_LINK_CONSISTENT_CANDIDATE"]
        self.assertEqual([p["evidence_refs"] for p in pair], [["o-grocery", "p-grocery"]])
        self.assertFalse(any(p["kind"] == "PROBABLE_DUPLICATE" and
                             p["evidence_refs"] == ["o-grocery", "p-grocery"]
                             for p in self.result["proposals"]))
        isolated = propose([self.rows[0], self.rows[1]], [], self.attestations)
        self.assertEqual(isolated["proposal_counts"],
                         {"REVIEWED_LINK_CONSISTENT_CANDIDATE": 1})

    def test_same_source_repeat_and_conflict_are_separate(self) -> None:
        counts = self.result["proposal_counts"]
        self.assertEqual(counts["SAME_SOURCE_REPEAT"], 1)
        self.assertEqual(counts["IDENTITY_DIVERGENCE"], 1)

    def test_same_source_description_revision_is_not_exact_repeat(self) -> None:
        base = self.rows[1]
        changed = Observation("o-description-changed", base.owner, base.source,
                              base.institution, base.source_account, base.canonical_account,
                              base.source_id, base.occurred_on, base.amount, base.currency,
                              "Updated source description")
        result = propose([base, changed], [])
        self.assertEqual(result["proposal_counts"], {"IDENTITY_DIVERGENCE": 1})

    def test_same_fitid_in_different_accounts_is_not_identity_collision(self) -> None:
        base = self.rows[1]
        other = Observation("o-same-id-other-account", base.owner, base.source,
                            base.institution, "other-source-account", "other-checking",
                            base.source_id, base.occurred_on, base.amount, base.currency,
                            base.description)
        result = propose([base, other], [])
        self.assertNotIn("IDENTITY_DIVERGENCE", result["proposal_counts"])
        self.assertNotIn("PROBABLE_DUPLICATE", result["proposal_counts"])

    def test_pending_to_posted_requires_version_review(self) -> None:
        base = self.rows[1]
        pending = Observation("o-pending-version", base.owner, base.source,
                              base.institution, base.source_account, base.canonical_account,
                              base.source_id, base.occurred_on, base.amount, base.currency,
                              base.description, status="PENDING")
        result = propose([base, pending], [])
        self.assertEqual(result["proposal_counts"], {"SOURCE_STATUS_TRANSITION_REVIEW": 1})

    def test_card_transfer_reversal_are_relationships(self) -> None:
        kinds = self.result["proposal_counts"]
        for kind in ("TRANSFER_PAIR_CANDIDATE", "CARD_SETTLEMENT_CANDIDATE",
                     "REVERSAL_PAIR_CANDIDATE"):
            self.assertEqual(kinds[kind], 1)

    def test_cross_account_and_currency_never_match(self) -> None:
        for proposal in self.result["proposals"]:
            if proposal["kind"] in {"PROBABLE_DUPLICATE", "AMOUNT_DIVERGENCE_CANDIDATE"}:
                self.assertNotIn("o-other-account", proposal["evidence_refs"])
                self.assertNotIn("o-usd", proposal["evidence_refs"])

    def test_unmatched_requires_coverage_for_gap_claim(self) -> None:
        by_ref = {tuple(p["evidence_refs"]): p["kind"] for p in self.result["proposals"]
                  if len(p["evidence_refs"]) == 1}
        self.assertEqual(by_ref[("c-income",)], "SOURCE_GAP_CANDIDATE")
        self.assertEqual(by_ref[("pluggy-purchase",)], "UNMATCHED_COVERAGE_UNVERIFIED")

    def test_zero_effect_stability_and_no_private_io(self) -> None:
        self.assertEqual(self.result, propose(*fixture()))
        self.assertEqual(self.result["financial_writes"], 0)
        self.assertTrue(all(p["financial_writes"] == 0 and p["certified_balance_delta"] is None
                            and p["budget_delta"] is None and p["health_delta"] is None
                            for p in self.result["proposals"]))
        self.assertLess(self.result["total_candidate_comparisons"],
                        self.result["naive_cross_source_comparisons"])

    def test_reject_cross_owner_attestation(self) -> None:
        other = Observation("alien", "other-owner", "CSV", "bank-demo", "checking",
                            "checking", "a1", date(2026, 1, 15), Decimal("-50"),
                            "BRL", "Synthetic")
        with self.assertRaises(ValueError):
            propose(self.rows + [other], self.coverage,
                    [Attestation("p-grocery", "alien", "decision-synthetic-x")])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=[__file__], exit=False)
    if args.json or not args.test:
        print(json.dumps(propose(*fixture()), indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
