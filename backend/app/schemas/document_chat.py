from datetime import datetime

from pydantic import BaseModel, Field


class DocumentSource(BaseModel):
    document_id: str
    filename: str
    page: int


class DocumentChatRequest(BaseModel):
    conversation_id: str | None = None
    document_ids: list[str] = Field(min_length=1)
    message: str = Field(min_length=1, max_length=8000)
    response_style: str | None = None


class DocumentChatResponse(BaseModel):
    conversation_id: str
    answer: str
    sources: list[DocumentSource]
    assistant_message_id: str | None = None
    user_message_id: str | None = None
    created_at: datetime | None = None
