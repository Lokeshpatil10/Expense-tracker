import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app import database


class User(database.Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    display_name = Column(String(100), nullable=False)
    email = Column(String(254), unique=True, nullable=True, index=True)
    phone_number = Column(String(20), unique=True, nullable=True, index=True)
    password_hash = Column(Text, nullable=True)
    preferred_currency = Column(CHAR(3), nullable=False, default="INR")
    opening_available_funds = Column(Numeric(14, 2), nullable=True)
    opening_funds_currency = Column(CHAR(3), nullable=True)
    theme = Column(String(10), nullable=False, default="system")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    auth_identities = relationship(
        "AuthIdentity", back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("theme IN ('system', 'light', 'dark')", name="ck_users_theme"),
        CheckConstraint(
            "(opening_available_funds IS NULL AND opening_funds_currency IS NULL) "
            "OR (opening_available_funds IS NOT NULL "
            "AND opening_funds_currency IS NOT NULL)",
            name="ck_users_opening_funds_pair",
        ),
    )
