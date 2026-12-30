import calendar
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Optional
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
NON_NULLABLE_UPDATE_FIELDS = ("limit_amount", "currency", "thresholds")
DEFAULT_THRESHOLDS = (Decimal("75.00"), Decimal("90.00"), Decimal("100.00"))
MAX_THRESHOLDS = 10
ThresholdValue = Annotated[Decimal, Field(gt=0, le=Decimal("999.99"), decimal_places=2)]


def _validate_thresholds(value: Optional[list[Decimal]]) -> Optional[list[Decimal]]:
    if value is None:
        return None
    if len(value) > MAX_THRESHOLDS:
        raise ValueError(f"At most {MAX_THRESHOLDS} thresholds are allowed")
    if len(set(value)) != len(value):
        raise ValueError("Thresholds must not contain duplicates")
    return sorted(value)


def parse_budget_month(month: str) -> tuple[date, date]:
    trimmed = month.strip()
    if not MONTH_PATTERN.fullmatch(trimmed):
        raise ValueError("Month must be in YYYY-MM format")
    year_text, month_text = trimmed.split("-")
    year = int(year_text)
    month_number = int(month_text)
    try:
        period_start = date(year, month_number, 1)
    except ValueError as exc:
        raise ValueError("Month must be in YYYY-MM format") from exc
    last_day = calendar.monthrange(year, month_number)[1]
    period_end = date(year, month_number, last_day)
    return period_start, period_end


def _validate_currency(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    normalized = value.strip().upper()
    if not normalized.isascii() or not normalized.isalpha() or len(normalized) != 3:
        raise ValueError("Currency must be a 3-letter ISO code")
    return normalized


class BudgetCreate(BaseModel):
    category_id: UUID
    month: str
    limit_amount: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    currency: Optional[str] = None
    thresholds: list[ThresholdValue] = Field(
        default_factory=lambda: list(DEFAULT_THRESHOLDS)
    )

    @field_validator("month")
    @classmethod
    def validate_month(cls, value: str) -> str:
        trimmed = value.strip()
        parse_budget_month(trimmed)
        return trimmed

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: Optional[str]) -> Optional[str]:
        return _validate_currency(value)

    @field_validator("thresholds")
    @classmethod
    def validate_thresholds(cls, value: list[Decimal]) -> list[Decimal]:
        return _validate_thresholds(value) or []


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit_amount: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2)
    currency: Optional[str] = None
    thresholds: Optional[list[ThresholdValue]] = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: Optional[str]) -> Optional[str]:
        return _validate_currency(value)

    @field_validator("thresholds")
    @classmethod
    def validate_thresholds(
        cls, value: Optional[list[Decimal]]
    ) -> Optional[list[Decimal]]:
        return _validate_thresholds(value)

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> "BudgetUpdate":
        for field_name in NON_NULLABLE_UPDATE_FIELDS:
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"{field_name} must not be null")
        return self


class BudgetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category_id: UUID
    limit_amount: Decimal
    currency: str
    period_start: date
    period_end: date
    amount_spent: Decimal
    remaining_amount: Decimal
    thresholds: list[Decimal] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @field_serializer(
        "limit_amount",
        "amount_spent",
        "remaining_amount",
    )
    def serialize_amounts(self, value: Decimal) -> str:
        return f"{value}"

    @field_serializer("thresholds")
    def serialize_thresholds(self, values: list[Decimal]) -> list[float]:
        return [float(value) for value in values]


class BudgetListResponse(BaseModel):
    items: list[BudgetRead]
    page: int
    limit: int
    total: int
    total_pages: int
