from sqlalchemy import Column, ForeignKey, Index, String

from core.database import Base


class PreventiveServiceEquipmentType(Base):
    __tablename__ = "preventive_service_equipment_types"
    __table_args__ = (Index("ix_preventive_service_equipment_types_type", "equipment_type_id"),)

    service_id = Column(String, ForeignKey("services.id", ondelete="RESTRICT"), primary_key=True)
    equipment_type_id = Column(
        String, ForeignKey("equipment_types.id", ondelete="RESTRICT"), primary_key=True,
    )
