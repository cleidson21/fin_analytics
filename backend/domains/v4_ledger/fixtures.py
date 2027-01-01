"""Strictly synthetic V4-01 fixtures covering Pluggy Nubank nuances, OFX/CSV Smart Import, and historical Pierre.

Contains ZERO real account numbers, balances, institutions data, or personal identifiers.
Covers:
- POSTED bank transactions + historical PENDING credit card rows (NOT mislabelled as in-flight) + recent PENDING
- Missing credit card bills (BILLS: UNAVAILABLE)
- Missing providerId + reconnection with new itemId / transactionId (RECONNECTION_CANDIDATE)
- Cross-source probable duplicate (Pluggy vs OFX)
- Internal transfer & credit card payment candidates (separated from consumption categories)
- Investment positions without averagePrice / cost basis (cost_basis_status = UNAVAILABLE_IN_SOURCE)
- Unknown subtype INTEREST investment event limitation
"""
from __future__ import annotations

from datetime import date
from typing import Any

from backend.domains.data_hub.adapters import parse_csv_versioned, parse_ofx_xml
from backend.domains.v4_ledger.normalizers import (
    NormalizedBatch,
    normalize_pierre_historical_payload,
    normalize_pluggy_payload,
    normalize_smart_import_parse_result,
)

SYNTHETIC_AS_OF = date(2026, 12, 31)


def build_synthetic_pluggy_nubank_batch() -> NormalizedBatch:
    payload: dict[str, Any] = {
        "retrieved_at": "2026-12-31T12:00:00Z",
        "investment_events_unknown_subtype": True,
        "item": {
            "id": "syn-pluggy-item-nu-001",
            "institution_name": "Nubank (Sintético)",
            "institution_code": "0260",
            "connector_kind": "OPEN_FINANCE",
            "consent_state": "ACTIVE",
            "consent_expires_at": "2027-12-31T00:00:00Z",
            "last_updated_at": "2026-12-31T11:55:00Z",
        },
        "accounts": [
            {
                "id": "syn-nu-bank-01",
                "name": "Conta Digital Principal",
                "canonical_hint_key": "Conta Digital Principal",
                "type": "BANK",
                "subtype": "CHECKING_ACCOUNT",
                "currencyCode": "BRL",
                "number": "****1001",
            },
            {
                "id": "syn-nu-card-01",
                "name": "Cartão de Crédito Principal",
                "canonical_hint_key": "Cartão de Crédito Principal",
                "type": "CREDIT",
                "subtype": "CREDIT_CARD",
                "currencyCode": "BRL",
                "number": "****4099",
            },
            {
                "id": "syn-nu-sav-01",
                "name": "Reserva de Emergência",
                "canonical_hint_key": "Reserva de Emergência",
                "type": "BANK",
                "subtype": "SAVINGS_ACCOUNT",
                "currencyCode": "BRL",
                "number": "****2002",
            },
        ],
        # Explicitly empty bills list matching real Nubank pilot limitation
        "bills": [],
        "transactions": [
            # 1. Bank POSTED with exact Pluggy category (Supermarkets)
            {
                "id": "plg-tx-001",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-20",
                "amount": "-184.90",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "SUPERMERCADO HORIZONTE",
                "merchant": {"name": "Supermercado Horizonte"},
                "categoryId": "05010000",
                "category": "Supermarkets",
            },
            # 2. Bank POSTED with generic Pluggy category ("Other") -> abstains for review!
            {
                "id": "plg-tx-002",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-22",
                "amount": "-95.00",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "LOJA BAIRRO SERVICOS",
                "merchant": {"name": "Loja Bairro Servicos"},
                "categoryId": "99000000",
                "category": "Other",
            },
            # 3. Bank POSTED repeat merchant (to verify rule creation applies to siblings!)
            {
                "id": "plg-tx-002b",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-24",
                "amount": "-62.50",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "LOJA BAIRRO SERVICOS FILIAL",
                "merchant": {"name": "Loja Bairro Servicos"},
                "categoryId": "99000000",
                "category": "Other",
            },
            # 4. Bank POSTED salary credit
            {
                "id": "plg-tx-003",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-05",
                "amount": "8500.00",
                "currencyCode": "BRL",
                "type": "CREDIT",
                "status": "POSTED",
                "description": "SALARIO MENSAL EMPRESA SINTETICA",
                "categoryId": "01010000",
                "category": "Income",
            },
            # 5. Transfer pair (bank -> savings, opposite sign exact Decimal)
            {
                "id": "plg-tx-004a",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-10",
                "amount": "-1000.00",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "Transferencia PIX entre contas",
                "categoryId": "03000000",
                "category": "Transfers",
            },
            {
                "id": "plg-tx-004b",
                "accountId": "syn-nu-sav-01",
                "providerId": None,
                "date": "2026-12-10",
                "amount": "1000.00",
                "currencyCode": "BRL",
                "type": "CREDIT",
                "status": "POSTED",
                "description": "PIX recebido reserva",
                "categoryId": "03000000",
                "category": "Transfers",
            },
            # 6. Credit card bill settlement pair (bank outflow + card credit)
            {
                "id": "plg-tx-005a",
                "accountId": "syn-nu-bank-01",
                "providerId": None,
                "date": "2026-12-15",
                "amount": "-1250.00",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "Pagamento fatura cartao",
                "categoryId": "03000000",
                "category": "Transfers",
            },
            {
                "id": "plg-tx-005b",
                "accountId": "syn-nu-card-01",
                "providerId": None,
                "date": "2026-12-15",
                "amount": "1250.00",
                "currencyCode": "BRL",
                "type": "CREDIT",
                "status": "POSTED",
                "description": "Pagamento recebido fatura",
                "categoryId": "03000000",
                "category": "Transfers",
            },
            # 7. Historical card PENDING (> 7 days old -> PENDING_UNVERIFIED_HISTORY, NOT mislabelled in-flight!)
            {
                "id": "plg-tx-006",
                "accountId": "syn-nu-card-01",
                "providerId": None,
                "date": "2026-11-18",
                "amount": "-149.90",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "PENDING",
                "description": "DROGARIA SAUDE CENTRAL",
                "merchant": {"name": "Drogaria Saude Central"},
                "categoryId": "07010000",
                "category": "Pharmacy",
                "creditCardMetadata": {"installmentNumber": 2, "totalInstallments": 4},
            },
            # 8. Recent card PENDING (<= 7 days old, no bill evidence -> PENDING_UNVERIFIED_HISTORY on missing bill)
            {
                "id": "plg-tx-007",
                "accountId": "syn-nu-card-01",
                "providerId": None,
                "date": "2026-12-29",
                "amount": "-42.00",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "PENDING",
                "description": "PADARIA ESTACAO",
                "merchant": {"name": "Padaria Estacao"},
                "categoryId": "05030000",
                "category": "Eating out",
            },
        ],
        # Observed investments WITHOUT averagePrice (exact Nubank pilot condition!)
        "investments": [
            {
                "id": "plg-inv-001",
                "accountId": "syn-nu-bank-01",
                "code": "SYNTH11",
                "name": "Fundo Imobiliário Sintético",
                "type": "EQUITY",
                "quantity": "15",
                "value": "102.50",
                "balance": "1537.50",
                "amountOriginal": "1480.00",
                "averagePrice": None,
                "currencyCode": "BRL",
                "date": "2026-12-31",
            },
            {
                "id": "plg-inv-002",
                "accountId": "syn-nu-bank-01",
                "code": "CDB-SYN-100",
                "name": "RDB Liquidez Diária Sintético",
                "type": "FIXED_INCOME",
                "quantity": "1",
                "value": "5210.45",
                "balance": "5210.45",
                "amountOriginal": "5000.00",
                "averagePrice": None,
                "currencyCode": "BRL",
                "date": "2026-12-31",
            },
        ],
    }
    return normalize_pluggy_payload(payload, as_of_date=SYNTHETIC_AS_OF)


def build_synthetic_pluggy_reconnection_batch() -> NormalizedBatch:
    """Simulates a Pluggy reconnection with a new itemId and new transactionId without providerId."""
    payload: dict[str, Any] = {
        "retrieved_at": "2026-12-31T13:00:00Z",
        "item": {
            "id": "syn-pluggy-item-nu-002-reconnected",
            "institution_name": "Nubank (Sintético · Reconexão)",
            "institution_code": "0260",
            "connector_kind": "OPEN_FINANCE",
            "consent_state": "ACTIVE",
        },
        "accounts": [
            {
                "id": "syn-nu-bank-01-reconnected",
                "name": "Conta Digital Principal",
                "canonical_hint_key": "Conta Digital Principal",
                "type": "BANK",
                "subtype": "CHECKING_ACCOUNT",
                "currencyCode": "BRL",
            }
        ],
        "bills": [],
        "transactions": [
            {
                "id": "plg-tx-reconnected-001",
                "accountId": "syn-nu-bank-01-reconnected",
                "providerId": None,
                "date": "2026-12-20",
                "amount": "-184.90",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "SUPERMERCADO HORIZONTE",
                "merchant": {"name": "Supermercado Horizonte"},
                "categoryId": "05010000",
                "category": "Supermarkets",
            }
        ],
        "investments": [],
    }
    return normalize_pluggy_payload(payload, as_of_date=SYNTHETIC_AS_OF)


def build_synthetic_smart_import_ofx_batch() -> NormalizedBatch:
    """Uses the real reusable `parse_ofx_xml` adapter from Data Hub 01."""
    ofx_bytes = b"""<?xml version="1.0" encoding="UTF-8"?>
<OFX>
  <SIGNONMSGSRSV1><SONRS><FI><ORG>NUBANK</ORG><FID>0260</FID></FI></SONRS></SIGNONMSGSRSV1>
  <BANKMSGSRSV1><STMTTRNRS><STMTRS>
    <CURDEF>BRL</CURDEF>
    <BANKACCTFROM><BANKID>0260</BANKID><ACCTID>1001-0</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>
    <BANKTRANLIST>
      <DTSTART>20261201</DTSTART><DTEND>20261231</DTEND>
      <STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261220</DTPOSTED><TRNAMT>-184.90</TRNAMT><FITID>OFX-FIT-01</FITID><MEMO>SUPERMERCADO HORIZONTE</MEMO></STMTTRN>
      <STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261226</DTPOSTED><TRNAMT>-78.30</TRNAMT><FITID>OFX-FIT-02</FITID><MEMO>POSTO AVENIDA COMBUSTIVEL</MEMO></STMTTRN>
    </BANKTRANLIST>
  </STMTRS></STMTTRNRS></BANKMSGSRSV1>
</OFX>"""
    parsed = parse_ofx_xml(
        ofx_bytes,
        institution_code="0260",
        external_account_id="1001-0",
        declared_currency="BRL",
    )
    return normalize_smart_import_parse_result(
        parsed,
        account_name="Conta Digital Principal",
        account_type="CHECKING",
        institution_name="Extrato OFX Sintético",
        canonical_hint_key="Conta Digital Principal",
    )


def build_synthetic_smart_import_csv_batch() -> NormalizedBatch:
    """Uses the real reusable `parse_csv_versioned` adapter from Data Hub 01."""
    csv_bytes = (
        "data;valor;descricao;fitid;tipo;moeda\n"
        "27/12/2026;-55,90;ASSINATURA STREAMING SINTETICO;CSV-FIT-01;DEBIT;BRL\n"
    ).encode("utf-8")
    parsed = parse_csv_versioned(
        csv_bytes,
        institution_code="CSV_BANCO",
        external_account_id="1001-0",
        declared_currency="BRL",
        layout_id="finanalytics.csv.generic.v1",
    )
    return normalize_smart_import_parse_result(
        parsed,
        account_name="Conta Digital Principal",
        account_type="CHECKING",
        institution_name="CSV Smart Import Sintético",
        canonical_hint_key="Conta Digital Principal",
    )


def build_synthetic_pierre_historical_batch() -> NormalizedBatch:
    payload: dict[str, Any] = {
        "retrieved_at": "2026-12-31T10:00:00Z",
        "snapshot_id": "syn-pierre-hist-2026-11",
        "institution_name": "Histórico Pierre V3 (Sintético)",
        "accounts": [
            {
                "external_id": "pierre-acct-01",
                "name": "Conta Digital Principal",
                "canonical_hint_key": "Conta Digital Principal",
                "type": "CHECKING",
                "currency": "BRL",
                "bank": "Nubank",
            }
        ],
        "transactions": [
            {
                "external_id": "pierre-tx-hist-01",
                "account_external_id": "pierre-acct-01",
                "date": "2026-11-10",
                "amount": "310.00",
                "currency": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": "ENERGIA ELETRICA RESIDENCIAL",
                "category": "Utilities",
            }
        ],
    }
    return normalize_pierre_historical_payload(payload)
