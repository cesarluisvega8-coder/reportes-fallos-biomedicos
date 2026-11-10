from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean, Date, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class EquipmentMaintenancePlan(Base):
    """Asignación de un plan preventivo a un equipo concreto."""

    __tablename__ = "equipment_maintenance_plans"

    id = Column(String, primary_key=True)
    equipment_id = Column(String, ForeignKey("equipment.id", ondelete="RESTRICT"), nullable=False)
    plan_template_id = Column(String, ForeignKey("maintenance_plan_templates.id", ondelete="RESTRICT"), nullable=False)
    start_date = Column(Date, nullable=False)
    next_due_date = Column(Date, nullable=True)
    custom_frequency_months = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    equipment = relationship("Equipment")
    plan_template = relationship("MaintenancePlanTemplate")

