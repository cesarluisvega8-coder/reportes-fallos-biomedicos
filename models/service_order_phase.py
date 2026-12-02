from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from core.database import Base


class ServiceOrderPhase(Base):
    __tablename__ = "service_order_phases"

    id = Column(String, primary_key=True)
    service_order_id = Column(String, ForeignKey("service_orders.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    changed_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)

    service_order = relationship("ServiceOrder", back_populates="phases")
