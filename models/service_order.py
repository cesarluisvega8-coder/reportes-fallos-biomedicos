from sqlalchemy import Column, String, DateTime, Text, Float, Date, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class ServiceOrder(Base):
    """Orden de trabajo asociada a un equipo."""

    __tablename__ = "service_orders"

    id = Column(String, primary_key=True)
    order_number = Column(String, unique=True, nullable=False)
    equipment_id = Column(String, ForeignKey("equipment.id", ondelete="RESTRICT"), nullable=False)
    order_type = Column(String, nullable=False)
    source = Column(String, nullable=False, default="manual")
    ticket_id = Column(String, ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True)
    equipment_maintenance_plan_id = Column(String, ForeignKey("equipment_maintenance_plans.id", ondelete="RESTRICT"), nullable=True)
    status = Column(String, nullable=False, default="pending")
    scheduled_date = Column(Date, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    performed_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    assisted_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    result_notes = Column(Text, nullable=True)
    downtime_hours = Column(Float, nullable=True)
    created_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    equipment = relationship("Equipment")
    ticket = relationship("Ticket")
    maintenance_plan = relationship("EquipmentMaintenancePlan")
    tasks = relationship("ServiceOrderTask", cascade="all, delete-orphan")

