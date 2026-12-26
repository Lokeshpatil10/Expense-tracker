from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class UserResponse(BaseModel):
    id: str
    display_name: str
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    preferred_currency: str = "INR"
    theme: str = "system"
    is_active: bool = True
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    preferred_currency: Optional[str] = Field(None, min_length=3, max_length=3)
    theme: Optional[str] = Field(None, max_length=10)