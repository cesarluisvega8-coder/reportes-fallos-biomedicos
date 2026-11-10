from sqlalchemy import Column, String, DateTime, Text, Date, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class Calibration(Base):
    """Registro de calibración de un equipo, hecha interna o externamente."""

    __tablename__ = "calibrations"

    id = Column(String, primary_key=True)
    equipment_id = Column(String, ForeignKey("equipment.id", ondelete="RESTRICT"), nullable=False)
    service_order_id = Column(String, ForeignKey("service_orders.id", ondelete="RESTRICT"), nullable=True, unique=True)
    equipment_document_id = Column(String, ForeignKey("equipment_documents.id", ondelete="RESTRICT"), nullable=True, unique=True)
    calibration_date = Column(Date, nullable=False)
    next_calibration_date = Column(Date, nullable=True)
    performed_by = Column(Text, nullable=True)
    is_external = Column(Boolean, default=False, nullable=False)
    result = Column(String, nullable=False, default="pending")
    result_notes = Column(Text, nullable=True)
    measurements = Column(JSONB, nullable=True)
    created_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    equipment = relationship("Equipment")
    service_order = relationship("ServiceOrder")
    document = relationship("EquipmentDocument")

