from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.types import JSON as GenericJSON

from ..database.base import Base
from ._uuid import uuid_str


class SearchRecord(Base):
    __tablename__ = "search_records"

    id = Column(String(36), primary_key=True, default=uuid_str, index=True)
    user_id = Column(String(36), nullable=False, index=True)
    conversation_id = Column(String(36), nullable=True, index=True)
    message = Column(Text, nullable=False)
    mode = Column(String(20), nullable=False, default="web")
    queries = Column(GenericJSON, nullable=True)
    sources = Column(GenericJSON, nullable=True)
    answer = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="completed")
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
