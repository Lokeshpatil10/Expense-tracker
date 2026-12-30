from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

DeliveryStatus = Literal["pending", "processing", "sent", "failed", "skipped"]


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    title: str
    message: str
    is_read: bool
    delivery_status: DeliveryStatus
    created_at: datetime
    sent_at: Optional[datetime]


class NotificationListResponse(BaseModel):
    items: list[NotificationRead]
    page: int
    limit: int
    total: int
    total_pages: int
    unread_count: int
