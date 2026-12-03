from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ResearchStartRequest(BaseModel):
    message: str = Field(min_length=3, max_length=4000)
    mode: Literal["quick", "standard", "deep"] = "standard"
    conversation_id: str | None = None


class ResearchStepOut(BaseModel):
    id: str
    step_index: int
    stage: str
    title: str
    query: str | None
    status: str
    detail: str | None
    sources_count: int
    created_at: datetime
    updated_at: datetime


class ResearchTaskOut(BaseModel):
    id: str
    conversation_id: str | None
    title: str
    request: str
    objective: str | None
    mode: str
    status: str
    current_stage: str | None
    progress: int
    queries: list[str]
    source_count: int
    findings: list[dict[str, Any]] | None = None
    report_preview: str | None = None
    error: str | None
    ai_requests: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ResearchTaskDetail(ResearchTaskOut):
    plan: list[dict[str, Any]] | None = None
    sources: list[dict[str, Any]]
    report: str | None = None
    steps: list[ResearchStepOut]


class ResearchTaskListResponse(BaseModel):
    items: list[ResearchTaskOut]
    total: int
    page: int
    page_size: int


class ResearchReportResponse(BaseModel):
    task_id: str
    title: str
    report: str
    sources: list[dict[str, Any]]
    completed_at: datetime | None


class ResearchContinueRequest(BaseModel):
    message: str | None = Field(default=None, max_length=4000)
