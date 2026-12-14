"""Recovery gates for retained MyProfit staging, using synthetic metadata only."""
from types import SimpleNamespace

from backend.application.services.myprofit_run_recovery import inspect_myprofit_recovery
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncStatus


def _run(provider=ProviderType.MYPROFIT_EVOLUCAO, **changes):
    row = ({"reference_month": "2024-01", "patrimonio": "100.00"}
           if provider == ProviderType.MYPROFIT_EVOLUCAO else
           {"ativo": "SYN3", "tipo": "DIVIDENDO", "data_pgto": "2024-01-15",
            "data_com": "2024-01-10", "recebido": "10.00"})
    row.update(source_line_no=2, staging_ordinal=1)
    metadata = {"source_sha256": "a" * 64, "parse_report": {"total_rows": 1, "errors": []},
                "staging_rows": [row]}
    metadata.update(changes.pop("metadata", {}))
    return SimpleNamespace(provider=provider, status=changes.pop("status", SyncStatus.FAILED),
                           error_message=changes.pop("error_message", None),
                           provider_metadata=metadata)


def test_only_intact_unconfirmed_staging_can_be_explicitly_resumed():
    for provider in (ProviderType.MYPROFIT_EVOLUCAO, ProviderType.MYPROFIT_PROVENTOS):
        result = inspect_myprofit_recovery(_run(provider), financial_rows=0)
        assert result["state"] == "AVAILABLE_FOR_EXPLICIT_RESUME"
        assert result["reason"] == "LEGACY_FAILED_WITH_INTACT_STAGING"
        assert result["requires_explicit_acknowledgement"] is True


def test_recovery_rejects_confirmed_rows_errors_and_incomplete_or_ambiguous_staging():
    assert inspect_myprofit_recovery(_run(), financial_rows=1)["reason"] == "RUN_ALREADY_HAS_FINANCIAL_ROWS"
    assert inspect_myprofit_recovery(_run(error_message="failure"), financial_rows=0)["reason"] == "CONFIRMATION_ERROR_REQUIRES_REVIEW"
    assert inspect_myprofit_recovery(_run(metadata={"source_sha256": None}), financial_rows=0)["reason"] == "SOURCE_HASH_UNAVAILABLE"
    assert inspect_myprofit_recovery(_run(metadata={"parse_report": {"total_rows": 2}}), financial_rows=0)["reason"] == "STAGING_INCOMPLETE"
    row = {"reference_month": "2024-01", "patrimonio": "100.00", "source_line_no": 2,
           "staging_ordinal": 1}
    duplicate = {**row, "source_line_no": 3, "staging_ordinal": 2}
    assert inspect_myprofit_recovery(_run(metadata={"staging_rows": [row, duplicate],
        "parse_report": {"total_rows": 2, "errors": []}}), financial_rows=0)["reason"] == "STAGING_FINANCIAL_IDENTITY_AMBIGUOUS"


def test_active_or_successful_run_cannot_enter_recovery():
    assert inspect_myprofit_recovery(_run(status=SyncStatus.RUNNING), financial_rows=0)["reason"] == "RUN_NOT_FAILED"
    assert inspect_myprofit_recovery(_run(status=SyncStatus.SUCCESS), financial_rows=0)["reason"] == "RUN_NOT_FAILED"


def test_recovery_uses_valid_rows_without_accepting_corrupt_report():
    run = _run(metadata={"parse_report": {"total_rows": 3, "valid_rows": 1,
                                            "warnings": ["ignored footer"], "errors": []}})
    assert inspect_myprofit_recovery(run, financial_rows=0)["state"] == "AVAILABLE_FOR_EXPLICIT_RESUME"
    for report in ({"total_rows": 0, "valid_rows": 1},
                   {"total_rows": 3, "valid_rows": 2},
                   {"total_rows": 3, "valid_rows": True}):
        run = _run(metadata={"parse_report": report})
        assert inspect_myprofit_recovery(run, financial_rows=0)["reason"] == "STAGING_INCOMPLETE"
