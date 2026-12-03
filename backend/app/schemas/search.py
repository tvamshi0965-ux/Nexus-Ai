from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SearchSource(BaseModel):
    url: str
    title: str
    snippet: str | None = None
    published_date: str | None = None
    fetched: bool = False
    rank: int = 0


class SearchAnalyzeRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    mode: Literal["normal", "web", "deep"] = "web"


class SearchAnalyzeResponse(BaseModel):
    needs_search: bool
    intent: str
    reason: str
    queries: list[str]


class SearchRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=8000)
    mode: Literal["normal", "web", "deep"] = "web"
    response_style: str | None = None


class SearchAnswerResponse(BaseModel):
    conversation_id: str
    answer: str
    sources: list[SearchSource]
    search_id: str | None = None
    assistant_message_id: str | None = None
    user_message_id: str | None = None
    created_at: datetime | None = None


class SearchHistoryItem(BaseModel):
    id: str
    conversation_id: str | None
    message: str
    mode: str
    status: str
    queries: list[str]
    source_count: int
    answer_preview: str | None = None
    created_at: datetime


class SearchHistoryResponse(BaseModel):
    items: list[SearchHistoryItem]


class SearchRecordDetail(BaseModel):
    id: str
    conversation_id: str | None
    message: str
    mode: str
    queries: list[str]
    sources: list[dict[str, Any]]
    answer: str | None
    status: str
    error: str | None
    created_at: datetime
