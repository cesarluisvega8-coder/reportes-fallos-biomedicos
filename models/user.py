from sqlalchemy import Column, String, DateTime, Boolean
from sqlalchemy.sql import func

from core.database import Base


class AppUser(Base):
    """Reportantes de WhatsApp. Separados de auth.users de Supabase."""

    __tablename__ = "app_users"

    id = Column(String, primary_key=True)
    phone_number = Column(String, unique=True, nullable=False, index=True)
    full_name = Column(String, nullable=True)
    position = Column(String, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
