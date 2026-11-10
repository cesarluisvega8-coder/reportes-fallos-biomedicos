from sqlalchemy import Column, String, DateTime, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from core.database import Base


class StaffProfile(Base):
    """Personal interno del portal, vinculado a Supabase Auth."""

    __tablename__ = "staff_profiles"

    id = Column(String, primary_key=True)
    auth_user_id = Column(UUID(as_uuid=True), unique=True, nullable=False)
    full_name = Column(String, nullable=False)
    position = Column(Text, nullable=True)
    role = Column(String, nullable=False, default="technician")
    phone_number = Column(String, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
