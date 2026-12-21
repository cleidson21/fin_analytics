"""Append-only D7 evidence and non-equivalent observed series transitions."""
from sqlalchemy import Column, ForeignKey, Index, String, Text, UniqueConstraint, Uuid

from backend.database.base import Base


class MyProfitEvolutionEvidenceBindingModel(Base):
    __tablename__ = "myprofit_evolution_evidence_bindings"
    id = Column(String(36), primary_key=True)
    run_id = Column(String(36), ForeignKey("sync_logs.id"), nullable=False, unique=True)
    owner_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    actor_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    account_id = Column(String(160), nullable=False)
    file_sha256 = Column(String(64), nullable=False)
    recorded_sha256 = Column(String(64))
    export_scope_declaration = Column(String(160), nullable=False)
    presentation_currency_observed = Column(String(3), nullable=False)
    staging_digest = Column(String(64), nullable=False)
    bound_at = Column(String(40), nullable=False)


class PortfolioEvolutionBaselineRowModel(Base):
    __tablename__ = "portfolio_evolution_baseline_rows"
    __table_args__ = (
        UniqueConstraint("source_run_id", "account_id", "reference_month"),
        Index("ix_evolution_baseline_temporal", "owner_id", "account_id", "reference_month", "known_at"),
    )
    id = Column(String(36), primary_key=True)
    transition_id = Column(String(36), nullable=False)
    owner_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    actor_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    account_id = Column(String(160), nullable=False)
    reference_month = Column(String(7), nullable=False)
    previous_run_id = Column(String(36), ForeignKey("sync_logs.id"), nullable=False)
    source_run_id = Column(String(36), ForeignKey("sync_logs.id"), nullable=False)
    source_sha256 = Column(String(64), nullable=False)
    export_scope_declaration = Column(String(160), nullable=False)
    presentation_currency_observed = Column(String(3), nullable=False)
    before_json = Column(Text, nullable=False)
    after_json = Column(Text, nullable=False)
    effects_digest = Column(String(64), nullable=False)
    reason = Column(String(500), nullable=False)
    known_at = Column(String(40), nullable=False)
