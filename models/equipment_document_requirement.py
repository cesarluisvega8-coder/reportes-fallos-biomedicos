from sqlalchemy import Column, String, DateTime, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class EquipmentDocumentRequirement(Base):
    """Indica qué tipos de documento aplican a cada equipo."""

    __tablename__ = "equipment_document_requirements"

    id = Column(String, primary_key=True)
    equipment_id = Column(String, ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False)
    document_type_id = Column(String, ForeignKey("equipment_document_types.id", ondelete="CASCADE"), nullable=False)
    applicability = Column(String, nullable=False, default="required")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("equipment_id", "document_type_id", name="uq_equipment_document_type"),
    )

    equipment = relationship("Equipment")
    document_type = relationship("EquipmentDocumentType")

