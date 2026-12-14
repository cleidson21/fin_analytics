"""Owned MyProfit position identity read; no market identity or 10.5-B valuation."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.application.exceptions.planning_portfolio_source_error import PlanningPortfolioSourceError
from backend.application.services.portfolio_readiness import read_portfolio_readiness
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


class OwnedAssetScopeUnavailable(Exception):
    """The existing owner/portfolio evidence cannot authorize a position read."""


_REPORTED_LISTED_CLASSES = {"STOCK", "FII", "BDR", "ETF", "ETF_GLOBAL", "STOCK_US"}


def list_owned_asset_details(db: Session, owner_id: UUID, as_of: date,
                             asset_id: str | None = None) -> dict:
    """Latest recorded position per catalog ID in one ADR-023 verified scope.

    The catalog ID is the stable navigation identity. A MyProfit label is never
    promoted into a certified ticker, issuer, custody or monetary authority.
    """
    try:
        readiness = read_portfolio_readiness(db, owner_id, as_of)
        if readiness["state"] == "BLOCKED":
            raise OwnedAssetScopeUnavailable()
    except PlanningPortfolioSourceError as error:
        raise OwnedAssetScopeUnavailable() from error
    aggregate = readiness.get("aggregate_observation")
    if aggregate is None or not aggregate.get("scope"):
        raise OwnedAssetScopeUnavailable()
    portfolio_scope = aggregate["scope"]
    stmt = select(PositionSnapshotModel, AssetModel).join(
        AssetModel, PositionSnapshotModel.asset_id == AssetModel.id).where(
            PositionSnapshotModel.account_id == portfolio_scope,
            PositionSnapshotModel.reference_date <= as_of.isoformat(),
        )
    if asset_id is not None:
        stmt = stmt.where(PositionSnapshotModel.asset_id == asset_id)
    rows = db.execute(stmt.order_by(PositionSnapshotModel.reference_date.desc(),
                                    PositionSnapshotModel.asset_id)).all()
    latest: dict[str, dict] = {}
    for position, asset in rows:
        if asset.id in latest:
            continue
        listed = asset.asset_class in _REPORTED_LISTED_CLASSES
        latest[asset.id] = {
            "identity": {
                "asset_id": asset.id,
                "kind": "REPORTED_LISTED_INSTRUMENT" if listed else "PRODUCT_WITHOUT_CERTIFIED_TICKER",
                "source_label": asset.ticker,
                "reported_symbol": asset.ticker if listed else None,
                "market": None, "issuer": None,
                "public_identity_state": "UNVERIFIED",
                "asset_class": asset.asset_class,
                "asset_class_source": asset.source,
            },
            "position": {
                "quantity": format(position.quantity, "f"),
                "average_purchase_price": format(position.avg_price, "f") if position.avg_price is not None else None,
                "reported_current_value": (format(position.current_value, "f")
                                           if position.current_value is not None else None),
                "value_status": "LEGACY_SEMANTICS_UNVERIFIED",
                "reference_date": position.reference_date,
                "reference_date_status": "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
                "custody": None, "custody_status": "NOT_CERTIFIED",
                "native_currency": None, "presentation_currency": None,
                "source": position.source_type, "run_id": position.run_id,
            },
        }
    return {"state": "OBSERVED_NOT_CERTIFIED" if latest else "NO_POSITIONS",
            "coverage": "OWNED_SCOPE_ONLY; POSITION_VALUATION_UNCERTIFIED",
            "portfolio_readiness": {"state": readiness["state"], "reasons": readiness["reasons"]},
            "items": list(latest.values())}
