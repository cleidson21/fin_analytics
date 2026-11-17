"""Application errors for ADR-023 portfolio-source resolution.

HTTP translation is intentionally deferred to TSK-10.3.10B2.
"""

from backend.application.exceptions.application_error import ApplicationError
from enum import Enum


class PortfolioSourceFailure(str, Enum):
    UNAVAILABLE = "UNAVAILABLE"
    NO_DATA = "NO_DATA"
    NO_ELIGIBLE_AS_OF = "NO_ELIGIBLE_AS_OF"
    FORBIDDEN = "FORBIDDEN"


class PlanningPortfolioSourceError(ApplicationError):
    def __init__(self, message: str, *, reason: PortfolioSourceFailure = PortfolioSourceFailure.UNAVAILABLE):
        super().__init__(message)
        self.reason = reason


class PlanningPortfolioSourceUnavailableError(PlanningPortfolioSourceError):
    """The selected certified portfolio source cannot be resolved."""


class PlanningPortfolioSourceAmbiguousError(PlanningPortfolioSourceError):
    """More than one canonical portfolio scope is eligible."""


class PlanningPortfolioSourceInconsistentError(PlanningPortfolioSourceError):
    """Persisted provenance or temporal data violates ADR-023 invariants."""
