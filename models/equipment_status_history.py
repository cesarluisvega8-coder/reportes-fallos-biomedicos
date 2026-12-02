from sqlalchemy import Column, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class EquipmentStatusHistory(Base):
    """Registro de cambios de estado operativo de un equipo.

    Permite mostrar "fuera de servicio desde ..." y mantener un histórico
    de paradas vinculado a órdenes de servicio.
    """

    __tablename__ = "equipment_status_history"

    id = Column(String, primary_key=True)
    equipment_id = Column(
        String, ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False
    )
    previous_status = Column(String, nullable=True)
    new_status = Column(String, nullable=False)
    changed_at = Column(DateTime(timezone=True), server_default=func.now())
    changed_by = Column(
        String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True
    )
    service_order_id = Column(
        String, ForeignKey("service_orders.id", ondelete="SET NULL"), nullable=True
    )
    notes = Column(Text, nullable=True)

    equipment = relationship("Equipment")
    changed_by_profile = relationship("StaffProfile", foreign_keys=[changed_by])
    service_order = relationship("ServiceOrder")
