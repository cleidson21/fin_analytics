"""Synthetic regressions for source parsing without changing historical facts."""
from backend.integrations.myprofit.parser import (
    MyProfitParser, parse_pt_br_amount, parse_pt_br_money_text,
    parse_pt_br_month, parse_pt_br_percentage,
)
import io
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, UploadFile

from backend.api.routers.governance import MAX_MYPROFIT_UPLOAD_BYTES, upload_import


def test_source_footer_does_not_drop_asset_names():
    content = (
        "Ativo;Qtd;Preço médio;Total atual\n"
        "TotalEnergies;1,00000001;R$ 10,50;R$ 11,00\n"
        "Fundo Multiativos;2;R$ 2,00;R$ 4,00\n"
        "26 ativos;;;R$ 15,00\n"
    ).encode()
    rows, report = MyProfitParser(content).parse_ativos()
    assert [row["ticker"] for row in rows] == ["TotalEnergies", "Fundo Multiativos"]
    assert rows[0]["quantity"] == "1.00000001"
    assert report["valid_rows"] == 2


def test_decimal_currency_and_month_edges_are_explicit():
    assert parse_pt_br_money_text("-R$ 10,50") == "-10.50"
    assert parse_pt_br_money_text("€ 10,50") == "10.50"
    assert parse_pt_br_amount("0,00000001") == "0.00000001"
    assert parse_pt_br_amount("0.681") == "0.681"
    assert parse_pt_br_percentage("5,45 %") == "0.0545"
    assert parse_pt_br_month("Set-22") is None
    assert parse_pt_br_month("Set-2022") == "2022-09"
    assert parse_pt_br_money_text("1.250") is None  # ambiguous grouping/decimal


@pytest.mark.asyncio
async def test_oversized_upload_is_rejected_before_import_persistence():
    source = UploadFile(filename="synthetic.csv", file=io.BytesIO(b"x" * (MAX_MYPROFIT_UPLOAD_BYTES + 1)))
    with pytest.raises(HTTPException) as error:
        await upload_import(source_type="MYPROFIT_ATIVOS", file=source, raw_text=None,
                            declared_effective_date=None, declared_export_date=None,
                            declared_export_scope=None, declared_native_currency=None,
                            declared_custody=None, current_user=SimpleNamespace(id=uuid4()),
                            session=None)
    assert error.value.status_code == 413
    assert error.value.detail == {"code": "IMPORT_FILE_TOO_LARGE"}
