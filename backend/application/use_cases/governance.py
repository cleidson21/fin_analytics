from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc, func
from sqlalchemy.orm import defer

from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.domain.enums.provider_type import ProviderType
from uuid import UUID, uuid4
import re

def _owner_values(user_id):
    owner = UUID(str(user_id))
    return (str(owner), owner.hex)

class GetGovernanceDashboardUseCase:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def execute(self, user_id) -> Dict[str, Any]:
        result = await self.session.execute(select(
            SyncLogModel,
            func.json_extract(SyncLogModel.provider_metadata, '$.parse_report.invalid_rows'),
        ).options(defer(SyncLogModel.provider_metadata)).where(
            func.lower(SyncLogModel.user_id).in_(_owner_values(user_id))))
        rows = list(result.all())
        logs = [log for log, _ in rows]
        
        total_runs = len(logs)
        confirmed_runs = sum(1 for log in logs if log.status == SyncStatus.SUCCESS)
        pending_runs = sum(1 for log in logs if log.status == SyncStatus.RUNNING)
        lines_inserted = sum(log.inserted for log in logs if log.inserted)
        lines_updated = sum(log.updated for log in logs if log.updated)
        failed_runs = sum(log.status == SyncStatus.FAILED for log in logs)
        lines_failed = (sum(value for _, value in rows if value is not None)
                        if all(value is not None for _, value in rows) else None)
        
        last_import = None
        if logs:
            sorted_logs = sorted(logs, key=lambda x: x.start_time, reverse=True)
            last_import = sorted_logs[0].start_time.isoformat() if sorted_logs[0].start_time else None
            
        return {
            "total_runs": total_runs,
            "confirmed_runs": confirmed_runs,
            "pending_runs": pending_runs,
            "lines_inserted": lines_inserted,
            "lines_updated": lines_updated,
            "lines_failed": lines_failed,
            "failed_runs": failed_runs,
            "last_import": last_import
        }

class GetGovernanceImportsUseCase:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def execute(self, user_id, limit: int = 10, offset: int = 0,
                      status: SyncStatus | None = None, q: str | None = None,
                      source_domain: str = "ALL") -> Dict[str, Any]:
        filters = [func.lower(SyncLogModel.user_id).in_(_owner_values(user_id))]
        if status is not None:
            filters.append(SyncLogModel.status == status)
        if source_domain == "PIERRE":
            filters.append(SyncLogModel.provider == ProviderType.PIERRE)
        elif source_domain == "MYPROFIT":
            filters.append(SyncLogModel.provider.in_((ProviderType.MYPROFIT_ATIVOS,
                ProviderType.MYPROFIT_EVOLUCAO, ProviderType.MYPROFIT_PROVENTOS)))
        statement = (select(SyncLogModel, func.json_extract(SyncLogModel.provider_metadata, '$.filename'),
                   func.json_extract(SyncLogModel.provider_metadata, '$.parse_report.total_rows'),
                   func.json_extract(SyncLogModel.provider_metadata, '$.parse_report.invalid_rows'))
            .options(defer(SyncLogModel.provider_metadata))
            .where(*filters).order_by(desc(SyncLogModel.start_time), desc(SyncLogModel.id)))
        needle = (q or "").strip().casefold()
        if needle:
            # Match only the disclosed basename. A private directory component
            # must not be searchable through the public list response.
            all_rows = list((await self.session.execute(statement)).all())
            matched = [row for row in all_rows if needle in
                ("API Pierre" if row[0].provider == ProviderType.PIERRE else
                 re.split(r"[/\\]", str(row[1]))[-1]).casefold()]
            total = len(matched)
            logs = matched[offset:offset + limit]
        else:
            logs = list((await self.session.execute(statement.limit(limit).offset(offset))).all())
            total = (await self.session.execute(select(func.count(SyncLogModel.id)).where(*filters))).scalar_one()
        
        items = []
        for log, filename, rows_read, rows_invalid in logs:
            items.append({
                "id": log.id,
                "source_type": log.provider.value,
                "file_name": "API Pierre" if log.provider.value == "PIERRE" else
                             (re.split(r"[/\\]", str(filename))[-1] if filename else ""),
                "started_at": log.start_time.isoformat() if log.start_time else "",
                "status": log.status.value,
                "rows_read": rows_read if rows_read is not None else (
                    log.transactions_synced if log.provider.value == "PIERRE" else None),
                "rows_inserted": log.inserted if log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL} else None,
                "rows_updated": log.updated if log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL} else None,
                "rows_failed": rows_invalid,
            })
            
        return {
            "items": items,
            "total": total, "limit": limit, "offset": offset
        }

class UploadImportUseCase:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def execute(self, user_id: str, source_type: str, file_content: bytes, filename: str,
                      declarations: Dict[str, str] | None = None) -> Dict[str, Any]:
        import hashlib
        from backend.infrastructure.persistence.models.sync_log import SyncStatus
        from backend.domain.enums.provider_type import ProviderType
        from backend.integrations.myprofit.parser import MyProfitParser

        admitted = {"MYPROFIT_ATIVOS", "MYPROFIT_EVOLUCAO", "MYPROFIT_PROVENTOS"}
        if source_type not in admitted:
            raise ValueError("Tipo de importação não admitido neste fluxo")
        provider = ProviderType(source_type)

        try:
            parser = MyProfitParser(file_content)

            if source_type == "MYPROFIT_ATIVOS":
                # Validação de headers + filtragem de linha de totais
                rows, parse_report = parser.parse_ativos()

                if parse_report.get("errors"):
                    raise ValueError(
                        f"Arquivo incompatível com o tipo {source_type}: "
                        + "; ".join(parse_report["errors"])
                    )
            elif source_type == "MYPROFIT_EVOLUCAO":
                # Validação e parse para Evolução
                rows, parse_report = parser.parse_evolucao()

                if parse_report.get("errors"):
                    raise ValueError(
                        f"Arquivo incompatível com o tipo {source_type}: "
                        + "; ".join(parse_report["errors"])
                    )
            elif source_type == "MYPROFIT_PROVENTOS":
                rows, parse_report = parser.parse_proventos()

                if parse_report.get("errors"):
                    raise ValueError(
                        f"Arquivo incompatível com o tipo {source_type}: "
                        + "; ".join(parse_report["errors"])
                    )
            else:
                # Modo genérico para outros tipos (backward compatibility)
                rows = parser.parse()
                parse_report = {
                    "total_rows": len(rows),
                    "valid_rows": len(rows),
                    "errors": [],
                    "warnings": [],
                }

        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"Erro ao parsear arquivo: {str(e)}")

        # The current destination schema cannot distinguish duplicate asset
        # custody rows or duplicate monetary events within one source run.
        if source_type == "MYPROFIT_ATIVOS":
            keys = [row["ticker"] for row in rows]
        elif source_type == "MYPROFIT_EVOLUCAO":
            keys = [row["reference_month"] for row in rows]
        elif source_type == "MYPROFIT_PROVENTOS":
            keys = [(row["ativo"], row["tipo"], row["data_pgto"], row["data_com"], row["recebido"])
                    for row in rows]
        else:
            keys = []
        if len(keys) != len(set(keys)):
            raise ValueError("Arquivo contém identidades MyProfit duplicadas; revisão da origem é necessária.")
        if not rows:
            raise ValueError("Arquivo sem linhas financeiras válidas; nenhuma execução foi criada.")

        for index, row in enumerate(rows):
            if source_type.startswith("MYPROFIT_"):
                row["staging_ordinal"] = index + 1
        log = SyncLogModel(
            id=str(uuid4()),
            user_id=str(user_id) if user_id else None,
            provider=provider,
            status=SyncStatus.RUNNING,
            transactions_synced=len(rows),
            provider_metadata={
                "source_type": source_type,
                "filename": filename,
                "source_sha256": hashlib.sha256(file_content).hexdigest(),
                "declarations": declarations or {},
                "staging_rows": rows,
                "parse_report": parse_report,
            }
        )
        run_id = log.id
        source_sha256 = log.provider_metadata["source_sha256"]
        self.session.add(log)
        await self.session.commit()

        return {
            "run_id": run_id,
            "source_sha256": source_sha256,
            "preview": {
                "detected_file_type": source_type,
                "total_rows": parse_report.get("total_rows", len(rows)),
                "valid_rows": len(rows),
                "invalid_rows": parse_report.get("total_rows", len(rows)) - len(rows),
                "errors": parse_report.get("errors", []),
                "warnings": parse_report.get("warnings", []),
                "columns": {
                    "required": parse_report.get("required_columns", []),
                    "optional": parse_report.get("optional_columns", []),
                    "missing": parse_report.get("missing_columns", []),
                    "ignored": parse_report.get("ignored_columns", []),
                },
            }
        }
