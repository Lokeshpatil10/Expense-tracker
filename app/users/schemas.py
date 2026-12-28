from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_serializer,
    field_validator,
)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    preferred_currency: str = "INR"
    opening_available_funds: Optional[Decimal] = None
    opening_funds_currency: Optional[str] = None
    theme: str = "system"
    is_active: bool = True
    created_at: datetime

    @field_serializer("opening_available_funds")
    def serialize_opening_available_funds(
        self, value: Optional[Decimal]
    ) -> Optional[str]:
        if value is None:
            return None
        return f"{value:.2f}"


class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    preferred_currency: Optional[str] = Field(None, min_length=3, max_length=3)
    opening_available_funds: Optional[Decimal] = Field(
        None, max_digits=14, decimal_places=2
    )
    opening_funds_currency: Optional[str] = None
    theme: Optional[Literal["system", "light", "dark"]] = None

    @field_validator("opening_funds_currency")
    @classmethod
    def validate_opening_funds_currency(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized.isascii() or not normalized.isalpha() or len(normalized) != 3:
            raise ValueError("Opening funds currency must be a 3-letter ISO code")
        return normalized


class AvailableFundsSummary(BaseModel):
    currency: str
    has_opening_funds: bool
    opening_available_funds: Optional[Decimal] = None
    recorded_income: Decimal
    recorded_expenses: Decimal
    tracked_available_funds: Optional[Decimal] = None
    is_estimate: bool = True

    @field_serializer(
        "opening_available_funds",
        "recorded_income",
        "recorded_expenses",
        "tracked_available_funds",
    )
    def serialize_amounts(self, value: Optional[Decimal]) -> Optional[str]:
        if value is None:
            return None
        return f"{value:.2f}"
