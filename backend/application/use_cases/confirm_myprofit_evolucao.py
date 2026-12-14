"""
ConfirmMyProfitEvolucaoSyncUseCase

Processa a confirmação de uma importação MYPROFIT_EVOLUCAO:
1. Valida o SyncLog (existe? é MYPROFIT_EVOLUCAO? ainda RUNNING?)
2. Valida account_id
3. Parseia as staging_rows do provider_metadata
4. Faz UPSERT de PortfolioSnapshot
5. Atualiza SyncLog com status e contadores
6. Retorna relatório
"""

import uuid
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Dict, Any, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func

from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.application.services.myprofit_import_assessment import EVOLUTION_FIELDS, _stored_match
from backend.application.services.evolution_revision import snapshot_values, source_values, presentation_currency
from backend.infrastructure.persistence.models.wealth.portfolio_evolution_revision import PortfolioEvolutionRevisionModel
from backend.domain.enums.provider_type import ProviderType


def _to_decimal(value: Any) -> Optional[Decimal]:
    if value is None:
        return None
    try:
        number = Decimal(str(value))
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


class ConfirmMyProfitEvolucaoSyncUseCase:
    """
    Confirma e persiste uma importação MYPROFIT_EVOLUCAO.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def execute(
        self,
        run_id: str,
        account_id: str,
        owner_id=None,
        review_decisions: List[Dict[str, Any]] | None = None,
        commit: bool = True,
    ) -> Dict[str, Any]:
        """
        Executa a confirmação da importação.

        Args:
            run_id:          ID do SyncLog criado no upload.
            account_id:      ID da conta destino.

        Returns:
            Relatório detalhado da importação.
        """

        # 1. Carregar e validar o SyncLog
        result = await self.session.execute(
            select(SyncLogModel).where(SyncLogModel.id == run_id)
        )
        sync_log = result.scalar_one_or_none()

        if sync_log is None:
            raise ValueError(f"Importação '{run_id}' não encontrada.")

        if sync_log.provider.value != "MYPROFIT_EVOLUCAO":
            raise ValueError(
                f"Importação '{run_id}' é do tipo '{sync_log.provider.value}', "
                f"não 'MYPROFIT_EVOLUCAO'."
            )

        if sync_log.status != SyncStatus.RUNNING:
            raise ValueError(
                f"A importação '{run_id}' não está pendente de confirmação. "
                f"Status atual: {sync_log.status.value}"
            )

        if not account_id:
            raise ValueError("ID da conta (account_id) é obrigatório.")

        # 2. Carregar dados em staging
        metadata = sync_log.provider_metadata or {}
        staging_rows: List[Dict[str, Any]] = metadata.get("staging_rows", [])

        if not staging_rows:
            raise ValueError("Staging de Evolução vazio")

        decisions = {item["reference_month"]: item for item in (review_decisions or [])}
        if len(decisions) != len(review_decisions or []):
            raise ValueError("Decisões de competência duplicadas")
        if decisions and (owner_id is None or str(owner_id).replace("-", "").lower()
                          != str(sync_log.user_id).replace("-", "").lower()):
            raise ValueError("Titular da revisão incompatível")

        inserted_count = 0
        updated_count = 0
        existing_count = 0
        errors = []
        existing_rows = (await self.session.execute(select(PortfolioSnapshotModel).where(
            PortfolioSnapshotModel.account_id == account_id))).scalars().all()
        existing_by_month = {item.reference_month: item for item in existing_rows}
        if len(existing_by_month) != len(existing_rows):
            raise ValueError("Competência de destino ambígua")
        reviewed_months = set()
        processed_months = set()

        # 3. Processar cada linha
        for row in staging_rows:
            ref_month = row.get("reference_month")
            if (not isinstance(ref_month, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", ref_month)
                    or ref_month in processed_months):
                raise ValueError("Competência ausente, inválida ou duplicada no staging")
            processed_months.add(ref_month)

            if any(row.get(field) not in (None, "") and _to_decimal(row[field]) is None
                   for field in EVOLUTION_FIELDS):
                raise ValueError("Valor Decimal inválido no staging de Evolução")

            patrimonio = _to_decimal(row.get("patrimonio"))
            if patrimonio is None:
                errors.append(f"Patrimônio ausente para o mês {ref_month}.")
                continue

            # Montar payload
            values = {
                "account_id": account_id,
                "reference_month": ref_month,
                "patrimonio": patrimonio,
                "pct_mensal": _to_decimal(row.get("pct_mensal")),
                "pct_acumulada": _to_decimal(row.get("pct_acumulada")),
                "compras": _to_decimal(row.get("compras")),
                "vendas": _to_decimal(row.get("vendas")),
                "op_finalizadas": _to_decimal(row.get("op_finalizadas")),
                "proventos": _to_decimal(row.get("proventos")),
                "ibov_mensal": _to_decimal(row.get("ibov_mensal")),
                "ibov_acumulado": _to_decimal(row.get("ibov_acumulado")),
                "cdi_mensal": _to_decimal(row.get("cdi_mensal")),
                "cdi_acumulado": _to_decimal(row.get("cdi_acumulado")),
                "ipca_mensal": _to_decimal(row.get("ipca_mensal")),
                "ipca_acumulado": _to_decimal(row.get("ipca_acumulado")),
                "ifix_mensal": _to_decimal(row.get("ifix_mensal")),
                "ifix_acumulado": _to_decimal(row.get("ifix_acumulado")),
                "sp_mensal": _to_decimal(row.get("sp_mensal")),
                "sp_acumulado": _to_decimal(row.get("sp_acumulado")),
                "idiv_mensal": _to_decimal(row.get("idiv_mensal")),
                "idiv_acumulado": _to_decimal(row.get("idiv_acumulado")),
                "run_id": run_id,
                "source_type": "MYPROFIT_EVOLUCAO",
                "updated_at": datetime.utcnow()
            }

            existing = existing_by_month.get(ref_month)
            if existing is not None:
                changed = any(_stored_match(getattr(existing, field), values[field],
                                  2 if field in {"patrimonio", "compras", "vendas", "op_finalizadas", "proventos"} else 4) == "DIFFERENT"
                              for field in EVOLUTION_FIELDS)
                if changed:
                    decision = decisions.get(ref_month)
                    if (not decision or decision["source_line_no"] != row.get("source_line_no")
                            or decision["action"] not in {"KEEP_EXISTING", "ADMIT_SOURCE"}):
                        raise ValueError("Competência divergente sem decisão válida")
                    reviewed_months.add(ref_month)
                    previous = (await self.session.execute(select(SyncLogModel).where(
                        SyncLogModel.id == existing.run_id))).scalar_one()
                    old_meta = previous.provider_metadata or {}
                    new_meta = sync_log.provider_metadata or {}
                    before = snapshot_values(existing)
                    after = source_values(row, account_id, run_id)
                    revision = (await self.session.execute(select(func.max(
                        PortfolioEvolutionRevisionModel.revision)).where(
                        PortfolioEvolutionRevisionModel.account_id == account_id,
                        PortfolioEvolutionRevisionModel.reference_month == ref_month))).scalar_one() or 0
                    self.session.add(PortfolioEvolutionRevisionModel(
                        id=str(uuid.uuid4()), owner_id=owner_id, actor_id=owner_id,
                        account_id=account_id, reference_month=ref_month, revision=revision + 1,
                        decision=decision["action"],
                        before_json=json.dumps(before, sort_keys=True),
                        after_json=json.dumps(after, sort_keys=True),
                        previous_run_id=existing.run_id, source_run_id=run_id,
                        previous_sha256=old_meta.get("source_sha256"),
                        source_sha256=new_meta["source_sha256"],
                        export_scope=(new_meta.get("declarations") or {})["export_scope"],
                        presentation_currency=presentation_currency(row),
                        source_line_no=row["source_line_no"],
                        decision_fingerprint=decision["decision_fingerprint"],
                        reason=decision["reason"],
                        known_at=datetime.now(timezone.utc).isoformat(),
                    ))
                    if decision["action"] == "ADMIT_SOURCE":
                        for field in EVOLUTION_FIELDS:
                            setattr(existing, field, values[field])
                        existing.run_id = run_id
                        existing.source_type = ProviderType.MYPROFIT_EVOLUCAO.value
                        existing.updated_at = values["updated_at"]
                        updated_count += 1
                    else:
                        existing_count += 1
                    continue
                existing_count += 1
                continue
            self.session.add(PortfolioSnapshotModel(**values))
            inserted_count += 1

        # 5. Atualizar SyncLog
        if errors or reviewed_months != set(decisions):
            raise ValueError("Staging ou decisões de Evolução incompletos")
        sync_log.status = SyncStatus.SUCCESS

        sync_log.end_time = datetime.utcnow()
        if sync_log.start_time:
            sync_log.duration_seconds = (sync_log.end_time - sync_log.start_time).total_seconds()
        
        sync_log.inserted = inserted_count
        sync_log.updated = updated_count
        
        metadata["errors"] = errors
        sync_log.provider_metadata = metadata

        if commit:
            await self.session.commit()

        return {
            "run_id": run_id,
            "processed": len(staging_rows),
            "inserted": inserted_count,
            "existing": existing_count,
            "revised": len(reviewed_months),
            "errors": errors,
            "status": sync_log.status.value
        }
