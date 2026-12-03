from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.types import JSON as GenericJSON

from ..database.base import Base
from ._uuid import uuid_str


class ResearchTask(Base):
    __tablename__ = "research_tasks"

    id = Column(String(36), primary_key=True, default=uuid_str, index=True)
    user_id = Column(String(36), nullable=False, index=True)
    conversation_id = Column(String(36), nullable=True, index=True)
    title = Column(String(300), nullable=False)
    request = Column(Text, nullable=False)
    objective = Column(Text, nullable=True)
    mode = Column(String(20), nullable=False, default="standard")
    plan = Column(GenericJSON, nullable=True)
    status = Column(String(30), nullable=False, default="queued", index=True)
    current_stage = Column(String(80), nullable=True)
    progress = Column(Integer, nullable=False, default=0)
    queries = Column(GenericJSON, nullable=True)
    sources = Column(GenericJSON, nullable=True)
    findings = Column(GenericJSON, nullable=True)
    report = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    ai_requests = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    steps = relationship("ResearchStep", back_populates="task", cascade="all, delete-orphan", order_by="ResearchStep.step_index")


class ResearchStep(Base):
    __tablename__ = "research_steps"

    id = Column(String(36), primary_key=True, default=uuid_str, index=True)
    task_id = Column(String(36), ForeignKey("research_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    step_index = Column(Integer, nullable=False)
    stage = Column(String(40), nullable=False, default="search")
    title = Column(String(300), nullable=False)
    query = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="pending")
    detail = Column(Text, nullable=True)
    sources_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    task = relationship("ResearchTask", back_populates="steps")
