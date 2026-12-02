from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean, ForeignKey
from sqlalchemy.sql import func

from core.database import Base


class ServiceOrderTask(Base):
    """Tarea prevista o realizada dentro de una orden de servicio."""

    __tablename__ = "service_order_tasks"

    id = Column(String, primary_key=True)
    service_order_id = Column(String, ForeignKey("service_orders.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    task_kind = Column(String, nullable=False, default="verification")
    unit = Column(String, nullable=True)
    source_reference = Column(String, nullable=True)
    result = Column(String, nullable=True)
    measured_value = Column(String, nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    completed_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
