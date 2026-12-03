from datetime import datetime

from pydantic import BaseModel, Field


class ConversationResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class NewConversationResponse(BaseModel):
    conversation_id: str
    title: str


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class DeleteResponse(BaseModel):
    status: str = "deleted"
