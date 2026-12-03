from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from ..database.base import Base
from ._uuid import uuid_str


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=uuid_str, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    profile_image = Column(String(500), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    token_version = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
