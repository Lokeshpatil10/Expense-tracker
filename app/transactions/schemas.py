from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

TransactionType = Literal["income", "expense"]

NON_NULLABLE_UPDATE_FIELDS = ("amount", "type", "currency", "transaction_date")


def _validate_currency(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    normalized = value.strip().upper()
    if not normalized.isascii() or not normalized.isalpha() or len(normalized) != 3:
        raise ValueError("Currency must be a 3-letter ISO code")
    return normalized


def _validate_description(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Description must not be empty")
    return trimmed


def _validate_payment_method(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Payment method must not be empty")
    if len(trimmed) > 30:
        raise ValueError("Payment method must be at most 30 characters")
    return trimmed


class TransactionCreate(BaseModel):
    amount: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    type: TransactionType
    currency: Optional[str] = None
    category_id: Optional[UUID] = None
    transaction_date: date
    description: Optional[str] = None
    payment_method: Optional[str] = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: Optional[str]) -> Optional[str]:
        return _validate_currency(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: Optional[str]) -> Optional[str]:
        return _validate_description(value)

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: Optional[str]) -> Optional[str]:
        return _validate_payment_method(value)


class TransactionUpdate(BaseModel):
    amount: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2)
    type: Optional[TransactionType] = None
    currency: Optional[str] = None
    category_id: Optional[UUID] = None
    transaction_date: Optional[date] = None
    description: Optional[str] = None
    payment_method: Optional[str] = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: Optional[str]) -> Optional[str]:
        return _validate_currency(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: Optional[str]) -> Optional[str]:
        return _validate_description(value)

    @field_validator("payment_method")
    @classmethod
    def validate_payment_method(cls, value: Optional[str]) -> Optional[str]:
        return _validate_payment_method(value)

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> "TransactionUpdate":
        for field_name in NON_NULLABLE_UPDATE_FIELDS:
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"{field_name} must not be null")
        return self


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category_id: Optional[UUID]
    type: TransactionType
    amount: Decimal
    currency: str
    transaction_date: date
    description: Optional[str]
    payment_method: Optional[str]
    created_at: datetime
    updated_at: datetime

    @field_serializer("amount")
    def serialize_amount(self, amount: Decimal) -> str:
        return f"{amount:.2f}"


class TransactionListResponse(BaseModel):
    items: list[TransactionRead]
    page: int
    limit: int
    total: int
    total_pages: int
