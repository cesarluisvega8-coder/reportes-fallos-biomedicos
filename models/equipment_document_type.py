from sqlalchemy import Column, String, DateTime, Text, Boolean
from sqlalchemy.sql import func

from core.database import Base


class EquipmentDocumentType(Base):
    """Catálogo ampliable de tipos de documento asociados a equipos."""

    __tablename__ = "equipment_document_types"

    id = Column(String, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)
    requires_validity = Column(Boolean, default=False, nullable=False)
    requires_attachment = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
