from datetime import datetime

from pydantic import BaseModel, Field


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    status: str = "completed"
    created_at: datetime


class HistoryResponse(BaseModel):
    conversation_id: str
    messages: list[MessageResponse]
