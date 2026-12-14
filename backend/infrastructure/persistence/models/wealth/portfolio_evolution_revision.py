"""Immutable decisions about comparable MyProfit Evolution observations."""
from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid

from backend.database.base import Base


class PortfolioEvolutionRevisionModel(Base):
    __tablename__ = "portfolio_evolution_revisions"
    __table_args__ = (
        CheckConstraint("revision >= 1"),
        CheckConstraint("decision IN ('KEEP_EXISTING','ADMIT_SOURCE')"),
        UniqueConstraint("account_id", "reference_month", "revision"),
        UniqueConstraint("source_run_id", "account_id", "reference_month"),
        Index("ix_evolution_revisions_scope_time", "owner_id", "account_id", "reference_month", "known_at"),
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    actor_id = Column(Uuid, ForeignKey("users.id"), nullable=False)
    account_id = Column(String(160), nullable=False)
    reference_month = Column(String(7), nullable=False)
    revision = Column(Integer, nullable=False)
    decision = Column(String(24), nullable=False)
    before_json = Column(Text, nullable=False)
    after_json = Column(Text, nullable=False)
    previous_run_id = Column(String(36), ForeignKey("sync_logs.id"), nullable=False)
    source_run_id = Column(String(36), ForeignKey("sync_logs.id"), nullable=False)
    previous_sha256 = Column(String(64))
    source_sha256 = Column(String(64), nullable=False)
    export_scope = Column(String(160), nullable=False)
    presentation_currency = Column(String(3), nullable=False)
    source_line_no = Column(Integer, nullable=False)
    decision_fingerprint = Column(String(64), nullable=False)
    reason = Column(String(500), nullable=False)
    known_at = Column(String(40), nullable=False)
