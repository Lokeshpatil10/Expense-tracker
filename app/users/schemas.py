from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    preferred_currency: str = "INR"
    theme: str = "system"
    is_active: bool = True
    created_at: datetime


class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    preferred_currency: Optional[str] = Field(None, min_length=3, max_length=3)
    theme: Optional[Literal["system", "light", "dark"]] = None
