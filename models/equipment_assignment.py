from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.sql import func

from core.database import Base


class EquipmentAssignment(Base):
    """Asignación de un equipo a servicio y ubicación. Solo una vigente por equipo."""

    __tablename__ = "equipment_assignments"

    id = Column(String, primary_key=True)
    equipment_id = Column(String, ForeignKey("equipment.id"), nullable=False)
    service_id = Column(String, ForeignKey("services.id"), nullable=True)
    location_id = Column(String, ForeignKey("locations.id"), nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    ended_at = Column(DateTime(timezone=True), nullable=True)
    assigned_by = Column(String, ForeignKey("app_users.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
