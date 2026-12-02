from sqlalchemy import Column, String, DateTime, Text, Integer, ForeignKey
from sqlalchemy.sql import func

from core.database import Base


class MaintenancePlanTemplateTask(Base):
    """Tarea de un plan preventivo reutilizable."""

    __tablename__ = "maintenance_plan_template_tasks"

    id = Column(String, primary_key=True)
    plan_template_id = Column(String, ForeignKey("maintenance_plan_templates.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    task_kind = Column(String, nullable=False, default="verification")
    unit = Column(String, nullable=True)
    source_reference = Column(String, nullable=True)
    estimated_duration_minutes = Column(Integer, nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
