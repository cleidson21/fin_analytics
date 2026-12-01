from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from backend.domains.pierre.data_quality import evaluate_transactions, summarize


def tx(external_id, **changes):
    values = dict(provider="pierre", external_id=external_id, account_provider="pierre",
                  account_external_id="a", date=datetime(2026, 11, 5), amount=Decimal("10.00"),
                  currency="BRL", type="DEBIT", description="Serviço", effective_description="Serviço",
                  category="Casa", effective_category="Casa", status="POSTED",
                  governance_status="CLASSIFIED", economic_classification="SAIDA",
                  installment_number=None, total_installments=None, payer_name=None,
                  receiver_name=None, bill_id=None, investment_name=None)
    values.update(changes)
    return SimpleNamespace(**values)


class Money:
    def resolve(self, item):
        return SimpleNamespace(brl_amount=None if item.currency == "USD" else item.amount,
                               source="ORIGINAL_BRL" if item.currency == "BRL" else None,
                               reason="ACCOUNT_CURRENCY_NOT_AUTHORIZED" if item.currency == "USD" else None)


def test_rule_states_and_monthly_denominators():
    items = [tx("one"), tx("two", status="PENDING", governance_status="PENDING",
                          economic_classification=None, currency="USD", category=None,
                          effective_category=None, type="PIX"),
             tx("three", installment_number=3, total_installments=2, type="REFUND"),
             tx("four", date=datetime(2026, 11, 5), amount=Decimal("10.00"))]
    rows = evaluate_transactions(items, money=Money(), account_keys={("pierre", "a")}, today=date(2026, 11, 27))
    assert rows[1]["rules"]["GOV.MONEY.v1"]["state"] == "INDETERMINATE"
    assert rows[1]["rules"]["GOV.CATEGORY.v1"]["state"] == "INDETERMINATE"
    assert rows[1]["rules"]["GOV.PIX.v1"]["state"] == "INDETERMINATE"
    assert rows[0]["rules"]["GOV.PIX.v1"]["state"] == "NOT_APPLICABLE"
    assert rows[2]["rules"]["GOV.INSTALLMENT.v1"]["state"] == "INCONSISTENT"
    assert rows[2]["rules"]["GOV.REFUND.v1"]["state"] == "ATTENTION"
    assert rows[0]["rules"]["GOV.DUPLICATE.v1"]["state"] == "ATTENTION"
    metrics = summarize(rows, month="2026-11", source="pierre")
    assert metrics["affected_transactions"] == 4
    assert metrics["issue_occurrences"] > metrics["affected_transactions"]
    pix = next(item for item in metrics["rules"] if item["rule_id"] == "GOV.PIX.v1")
    assert pix["eligible"] == 1 and pix["evaluable"] == 0
    assert pix["quality_percent"] is None and pix["coverage_percent"] == "0.00"
    assert summarize([], month="2026-10", source=None)["rules"][0]["quality_percent"] is None


def test_type_specific_fields_never_required_for_generic_entries():
    items = [tx("a", type="TED", receiver_name="Destinatário"),
             tx("b", type="BOLETO"), tx("c", type="CREDIT_CARD", bill_id="bill"),
             tx("d", type="INVESTMENT", investment_name="Fundo"),
             tx("e", type="DEBIT", total_installments=3)]
    rows = evaluate_transactions(items, money=Money(), account_keys={("pierre", "a")}, today=date(2026, 11, 27))
    assert rows[0]["rules"]["GOV.TRANSFER.v1"]["state"] == "VALID"
    assert rows[1]["rules"]["GOV.BOLETO.v1"]["state"] == "INDETERMINATE"
    assert rows[2]["rules"]["GOV.CARD.v1"]["state"] == "VALID"
    assert rows[3]["rules"]["GOV.INVESTMENT.v1"]["state"] == "VALID"
    assert rows[4]["rules"]["GOV.INSTALLMENT.v1"]["state"] == "INDETERMINATE"
    assert rows[4]["rules"]["GOV.CARD.v1"]["state"] == "NOT_APPLICABLE"
