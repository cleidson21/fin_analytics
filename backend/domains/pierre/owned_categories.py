"""Stable owner-scoped labels over the existing composite category catalog."""
import unicodedata

from sqlalchemy import text

OWN_PROVIDER = "finanalytics"


def normalize_name(value: str) -> tuple[str, str]:
    name = unicodedata.normalize("NFC", value).strip()
    if (not 1 <= len(name) <= 120 or any(unicodedata.category(char).startswith("C") for char in name)):
        raise ValueError("Nome de categoria inválido")
    folded = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", name).casefold())
    normalized = " ".join("".join(char for char in folded if not unicodedata.combining(char)).split())
    return name, normalized


def owned_schema_ready(db) -> bool:
    return db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owned_categories'"))\
        .scalar_one_or_none() is not None


def owned_labels(db, owner_id) -> dict[str, dict]:
    if not owned_schema_ready(db):
        return {}
    rows = db.execute(text("SELECT category_name,display_name,archived,revision FROM owned_categories "
                           "WHERE user_id=:owner"), {"owner": owner_id.hex if hasattr(owner_id, "hex") else owner_id}).mappings()
    return {row["category_name"]: dict(row) for row in rows}


def category_label(provider: str, name: str | None, labels: dict[str, dict]) -> str | None:
    if provider == OWN_PROVIDER and name is not None:
        return labels.get(name, {}).get("display_name", name)
    return name
