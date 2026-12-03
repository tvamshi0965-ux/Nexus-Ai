from datetime import datetime
from typing import Any

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: str
    type: str
    title: str
    body: str | None = None
    is_read: bool
    metadata: dict[str, Any] | None = None
    created_at: datetime


class NotificationUpdateRequest(BaseModel):
    is_read: bool | None = None
