"""Portable P4 policy over typed observations, with a legacy measurement entry point."""
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum


GIB = 1_073_741_824
MAX_EVENT_BYTES = 65_536
MAX_ROW_BYTES = 131_072
MAX_SECTOR_BYTES = 65_536


@dataclass(frozen=True)
class AuditStoragePolicy:
    retention_months: int = 24
    capacity_bytes: int = GIB
    warning_percent: int = 80

    def __post_init__(self):
        if (type(self.retention_months) is not int or self.retention_months != 24
                or type(self.capacity_bytes) is not int or not 1 <= self.capacity_bytes <= GIB
                or type(self.warning_percent) is not int or self.warning_percent != 80):
            raise ValueError('Invalid P4 storage policy')


class CapacityState(str, Enum):
    NORMAL = 'NORMAL'
    WARNING = 'WARNING'
    BLOCKED = 'BLOCKED'
    UNAVAILABLE = 'UNAVAILABLE'


@dataclass(frozen=True)
class StorageObservation:
    """Non-secret storage facts. Custody and collection belong to the observer."""

    checked_at: datetime
    logical_database_bytes: int
    database_file_bytes: int
    journal_file_bytes: int
    allocated_bytes: int
    volume_available_bytes: int
    allocation_unit_bytes: int

    def __post_init__(self):
        if type(self.checked_at) is not datetime or self.checked_at.utcoffset() != timezone.utc.utcoffset(None):
            raise ValueError('Unverifiable observation time')
        for value in (self.logical_database_bytes, self.database_file_bytes, self.journal_file_bytes,
                      self.allocated_bytes, self.volume_available_bytes, self.allocation_unit_bytes):
            _nonnegative(value)
        if not 0 < self.allocation_unit_bytes <= 2**21:
            raise ValueError('Unsupported volume geometry')


@dataclass(frozen=True)
class CapacityDiagnostic:
    checked_at: datetime
    capacity_bytes: int
    state: CapacityState
    code: str
    logical_database_bytes: int | None = None
    database_file_bytes: int | None = None
    journal_file_bytes: int | None = None
    allocated_bytes: int | None = None
    occupied_bytes: int | None = None
    volume_available_bytes: int | None = None
    allocation_unit_bytes: int | None = None
    required_bytes: int | None = None
    reserved_results: int = 0


@dataclass(frozen=True)
class RetentionDiagnostic:
    checked_at: datetime
    retention_months: int
    records: int
    review_required_records: int
    required_chain_keys: int


def calendar_anniversary(value: datetime, months: int = 24) -> datetime:
    if value.tzinfo is None or value.utcoffset().total_seconds() != 0 or months != 24:
        raise ValueError('UTC calendar policy required')
    year, month = divmod(value.year * 12 + value.month - 1 + months, 12)
    return value.replace(year=year, month=month + 1,
                         day=min(value.day, monthrange(year, month + 1)[1]))


def _nonnegative(value):
    if type(value) is not int or value < 0 or value > 2**63 - 1:
        raise ValueError('Unverifiable storage measurement')
    return value


def classify(policy, *, occupied, available, required=0):
    for value in (occupied, available, required):
        _nonnegative(value)
    if (occupied >= policy.capacity_bytes or occupied + required > policy.capacity_bytes
            or available == 0 or available < required):
        return CapacityState.BLOCKED
    if occupied * 100 >= policy.capacity_bytes * policy.warning_percent:
        return CapacityState.WARNING
    return CapacityState.NORMAL


def assess(observation: StorageObservation, policy: AuditStoragePolicy) -> CapacityDiagnostic:
    """Evaluate supplied facts without consulting a platform, path or filesystem."""
    if type(observation) is not StorageObservation:
        raise ValueError('Storage observation required')
    occupied = max(observation.database_file_bytes + observation.journal_file_bytes,
                   observation.allocated_bytes,
                   observation.logical_database_bytes + observation.journal_file_bytes)
    state = classify(policy, occupied=occupied, available=observation.volume_available_bytes)
    return CapacityDiagnostic(
        observation.checked_at, policy.capacity_bytes, state, 'MEASURED',
        observation.logical_database_bytes, observation.database_file_bytes,
        observation.journal_file_bytes, observation.allocated_bytes, occupied,
        observation.volume_available_bytes, observation.allocation_unit_bytes,
    )


def measure(connection, policy):
    """Compatibility entry point; unsupported or failed observers never authorize I/O."""
    from backend.integrations.ai.windows_audit_capacity import observe
    return assess(observe(connection), policy)


def growth_pages(page_size, capacity):
    # Closed schema has four B-trees. Allow four balancing pages per level in
    # every tree, row overflow, and sixteen metadata/freelist/root pages. The
    # depth bound uses binary branching across the entire admitted page budget.
    # max_page_count additionally enforces this envelope for each transaction.
    depth = (capacity // page_size).bit_length() + 1
    overflow = (MAX_ROW_BYTES + page_size - 5) // (page_size - 4)
    return overflow + 4 * 4 * depth + 16


def admission(snapshot, policy, *, page_size, pending_results, current_writes=1):
    if (type(snapshot) is not CapacityDiagnostic or snapshot.state is CapacityState.UNAVAILABLE
            or type(page_size) is not int or page_size not in {512 << n for n in range(8)}):
        raise ValueError('Verifiable capacity and SQLite page size required')
    _nonnegative(pending_results)
    _nonnegative(current_writes)
    growth = growth_pages(page_size, policy.capacity_bytes) * page_size
    # One current append plus one future append for every unresolved INTENT.
    # Never discount SQLite freelist pages or promise a physical filesystem quota.
    future_growth = (current_writes + pending_results) * growth
    future_pages = (snapshot.logical_database_bytes + future_growth) // page_size
    # Pessimistic DELETE-journal envelope: every page, per-page record overhead,
    # and two maximum-size sector paddings/headers per record plus terminal space.
    # This deliberately exceeds the usual single-header journal size.
    journal = (future_pages * (page_size + 8 + 2 * MAX_SECTOR_BYTES) + 2 * MAX_SECTOR_BYTES
               if current_writes + pending_results else 0)
    rounding = 2 * snapshot.allocation_unit_bytes * (current_writes + pending_results)
    required = future_growth + journal + rounding
    state = classify(policy, occupied=snapshot.occupied_bytes,
                     available=snapshot.volume_available_bytes, required=required)
    return replace(snapshot, state=state, code='CAPACITY_INSUFFICIENT' if state is CapacityState.BLOCKED else 'ADMITTED',
                   required_bytes=required, reserved_results=pending_results)
