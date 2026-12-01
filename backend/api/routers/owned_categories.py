"""Governed own-category lifecycle; names never serve as permanent identities."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.domains.pierre.models import Category
from backend.domains.pierre.owned_categories import OWN_PROVIDER, normalize_name, owned_schema_ready

router = APIRouter(prefix="/categories/own", tags=["Owned Categories"])


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=120)


class CategoryChange(CategoryCreate):
    expected_revision: int = Field(ge=1)


class CategoryArchive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    archived: bool
    expected_revision: int = Field(ge=1)


def _ready(scope):
    if not owned_schema_ready(scope.db):
        raise HTTPException(503, detail={"code": "OWNED_CATEGORIES_SCHEMA_PENDING"})


def _row(db, owner, key):
    return db.execute(text("SELECT category_name,display_name,normalized_name,archived,revision "
                           "FROM owned_categories WHERE user_id=:owner AND category_name=:key"),
                      {"owner": owner, "key": key}).mappings().one_or_none()


def _event(db, owner, key, action, revision, label, archived):
    db.execute(text("INSERT INTO owned_category_events(user_id,category_name,action,revision,display_name,archived,changed_at) "
                    "VALUES (:owner,:key,:action,:revision,:label,:archived,:at)"),
               {"owner": owner, "key": key, "action": action, "revision": revision,
                "label": label, "archived": archived,
                "at": datetime.now(timezone.utc).isoformat(timespec="microseconds")})


def _public(row):
    return {"provider": OWN_PROVIDER, "name": row["category_name"],
            "display_name": row["display_name"], "archived": bool(row["archived"]),
            "revision": row["revision"], "origin": "OWNED"}


@router.get("")
def list_owned_categories(current_user: UserResponseDTO = Depends(get_current_user),
                          scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    _ready(scope)
    owner = current_user.id.hex
    rows = scope.db.execute(text("SELECT category_name,display_name,archived,revision FROM owned_categories "
                                 "WHERE user_id=:owner ORDER BY normalized_name"), {"owner": owner}).mappings()
    return [_public(row) for row in rows]


@router.post("", status_code=201, name="create_owned_category")
def create_owned_category(body: CategoryCreate, current_user: UserResponseDTO = Depends(get_current_user),
                          scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    _ready(scope)
    try:
        label, normalized = normalize_name(body.display_name)
    except ValueError:
        raise HTTPException(422, detail="Nome de categoria inválido") from None
    scope.begin_write("governance.write")
    db = scope.db
    owner, key = current_user.id.hex, "own_" + uuid4().hex
    try:
        db.add(Category(provider=OWN_PROVIDER, name=key, normalized_name=None))
        db.flush()
        db.execute(text("INSERT INTO owned_categories(user_id,category_name,display_name,normalized_name,archived,revision) "
                        "VALUES (:owner,:key,:label,:normalized,0,1)"),
                   {"owner": owner, "key": key, "label": label, "normalized": normalized})
        _event(db, owner, key, "CREATE", 1, label, False)
        scope.revalidate("governance.write")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Categoria própria com este nome já existe") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, detail="Categoria indisponível") from None
    return _public(_row(db, owner, key))


def _update(key, revision, *, label, normalized, archived, action, scope, owner):
    _ready(scope)
    scope.begin_write("governance.write")
    db = scope.db
    prior = _row(db, owner, key)
    if prior is None:
        raise HTTPException(404, detail="Categoria não encontrada")
    if prior["revision"] != revision:
        raise HTTPException(409, detail="Categoria alterada em outra sessão")
    try:
        result = db.execute(text("UPDATE owned_categories SET display_name=:label, normalized_name=:normalized, "
                                 "archived=:archived, revision=:next WHERE user_id=:owner AND category_name=:key "
                                 "AND revision=:previous"),
                            {"label": label, "normalized": normalized, "archived": archived, "next": revision + 1,
                             "owner": owner, "key": key, "previous": revision})
        if result.rowcount != 1:
            raise HTTPException(409, detail="Categoria alterada em outra sessão")
        _event(db, owner, key, action, revision + 1, label, archived)
        scope.revalidate("governance.write")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Categoria própria com este nome já existe") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, detail="Categoria indisponível") from None
    return _public(_row(db, owner, key))


@router.put("/{key}", name="rename_owned_category")
def rename_owned_category(key: str, body: CategoryChange,
                          current_user: UserResponseDTO = Depends(get_current_user),
                          scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    try:
        label, normalized = normalize_name(body.display_name)
    except ValueError:
        raise HTTPException(422, detail="Nome de categoria inválido") from None
    _ready(scope)
    prior = _row(scope.db, current_user.id.hex, key)
    if prior is None:
        raise HTTPException(404, detail="Categoria não encontrada")
    return _update(key, body.expected_revision, label=label, normalized=normalized,
                   archived=prior["archived"], action="RENAME", scope=scope, owner=current_user.id.hex)


@router.put("/{key}/archive", name="archive_owned_category")
def archive_owned_category(key: str, body: CategoryArchive,
                           current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    _ready(scope)
    prior = _row(scope.db, current_user.id.hex, key)
    if prior is None:
        raise HTTPException(404, detail="Categoria não encontrada")
    return _update(key, body.expected_revision, label=prior["display_name"],
                   normalized=prior["normalized_name"], archived=body.archived,
                   action="ARCHIVE" if body.archived else "REACTIVATE", scope=scope, owner=current_user.id.hex)


@router.get("/{key}/history")
def owned_category_history(key: str, current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    _ready(scope)
    owner = current_user.id.hex
    if _row(scope.db, owner, key) is None:
        raise HTTPException(404, detail="Categoria não encontrada")
    rows = scope.db.execute(text("SELECT action,revision,display_name,archived,changed_at "
                                 "FROM owned_category_events WHERE user_id=:owner AND category_name=:key ORDER BY revision"),
                            {"owner": owner, "key": key}).mappings()
    return [dict(row) for row in rows]
