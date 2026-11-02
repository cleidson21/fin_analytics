"""Replaceable ports for mandatory AI audit and optional telemetry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum

from backend.application.ai_runtime.audit import AIAuditEvent, AuditStage
from backend.application.ai_runtime.telemetry import AITelemetryMetric


class AuditGuarantee(IntEnum):
    VOLATILE = 1
    DURABLE = 2


@dataclass(frozen=True)
class DurableAuditReceipt:
    event_id: str
    request_id: str
    stage: AuditStage
    sequence: int
    chain_mac: str


class AIAuditSink(ABC):
    def record_confirmed(self, event: AIAuditEvent) -> DurableAuditReceipt:
        """Commit and independently verify this exact event, or fail closed.

        Existing volatile sinks intentionally cannot acknowledge durability.
        Implementations are trusted infrastructure, not model-selected objects.
        """
        raise NotImplementedError("Durable confirmation is unavailable.")

    @property
    @abstractmethod
    def guarantee(self) -> AuditGuarantee:
        """Return the strongest guarantee actually supplied by this sink."""
        ...

    @abstractmethod
    def emit(self, event: AIAuditEvent) -> None:
        """Emit one mandatory audit event or raise without exposing payloads."""
        ...


class AITelemetrySink(ABC):
    @abstractmethod
    def emit(self, metric: AITelemetryMetric) -> None:
        """Emit one optional metric; callers decide how failures are isolated."""
        ...
