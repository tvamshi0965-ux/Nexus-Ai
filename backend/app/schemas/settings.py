from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SettingsResponse(BaseModel):
    data: dict[str, Any]
    updated_at: datetime


class SettingsUpdateRequest(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)
