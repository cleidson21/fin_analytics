"""API attributes for user-governed Pierre transaction customization."""

from typing import Annotated, Literal
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.domains.pierre.models import Transaction


class CategoryIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    provider: Annotated[str, Field(min_length=1)]
    name: Annotated[str, Field(min_length=1)]


class CustomizationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    expected_revision: Annotated[int, Field(ge=0)]
    custom_description: str | None = None
    custom_category: CategoryIdentity | None = None

    @field_validator("custom_description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(unicodedata.category(char) == "Cc" for char in value):
            raise ValueError("Descrição contém caracteres de controle")
        text = unicodedata.normalize("NFC", value).strip()
        if not 1 <= len(text) <= 200:
            raise ValueError("Use uma descrição de 1 a 200 caracteres")
        return text

    @model_validator(mode="after")
    def require_change_field(self):
        if not self.model_fields_set & {"custom_description", "custom_category"}:
            raise ValueError("Informe ao menos uma personalização")
        return self


class CustomizationOut(BaseModel):
    revision: int
    custom_description: str | None
    custom_category: CategoryIdentity | None
    effective_description: str
    effective_category: str | None
    description_source: Literal["OBSERVED", "USER_OVERRIDE"]
    category_source: Literal["OBSERVED", "USER_OVERRIDE"]

    @classmethod
    def from_transaction(cls, tx: Transaction):
        category = (
            CategoryIdentity(provider=tx.custom_category_provider, name=tx.custom_category_name)
            if tx.custom_category_provider is not None else None
        )
        return cls(
            revision=tx.customization_revision,
            custom_description=tx.custom_description,
            custom_category=category,
            effective_description=tx.effective_description,
            effective_category=tx.effective_category,
            description_source="OBSERVED" if tx.custom_description is None else "USER_OVERRIDE",
            category_source="OBSERVED" if category is None else "USER_OVERRIDE",
        )
