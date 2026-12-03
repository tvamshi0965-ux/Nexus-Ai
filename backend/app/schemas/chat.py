from datetime import datetime

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None
    response_style: str | None = Field(default=None, max_length=32)
    regenerate: bool = False


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    assistant_message_id: str
    user_message_id: str | None = None
    created_at: datetime
