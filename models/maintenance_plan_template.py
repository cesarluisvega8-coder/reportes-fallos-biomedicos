from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class MaintenancePlanTemplate(Base):
    """Esquema preventivo reutilizable."""

    __tablename__ = "maintenance_plan_templates"

    id = Column(String, primary_key=True)
    equipment_type_id = Column(String, ForeignKey("equipment_types.id", ondelete="RESTRICT"), nullable=True)
    service_id = Column(String, ForeignKey("services.id", ondelete="RESTRICT"), nullable=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)
    default_frequency_months = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    tasks = relationship("MaintenancePlanTemplateTask", cascade="all, delete-orphan", lazy="selectin",
                         order_by="MaintenancePlanTemplateTask.order_index")
