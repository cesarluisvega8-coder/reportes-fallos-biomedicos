from sqlalchemy import Column, String, DateTime, Text, Boolean, Date, ForeignKey, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class Equipment(Base):
    """Identidad permanente de un equipo biomédico."""

    __tablename__ = "equipment"

    id = Column(String, primary_key=True)
    internal_code = Column(String, unique=True, nullable=False)
    public_identifier = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)

    equipment_type_id = Column(String, ForeignKey("equipment_types.id"), nullable=False)
    equipment_type_name = Column(String, nullable=False)

    manufacturer = Column(String, nullable=True)
    model = Column(String, nullable=True)
    serial_number = Column(String, nullable=True)
    inventory_number = Column(String, nullable=True)

    # Ubicación y responsable actuales
    headquarter_id = Column(String, ForeignKey("headquarters.id"), nullable=False)
    service_id = Column(String, ForeignKey("services.id"), nullable=False)
    # Legacy catalog link remains nullable for historical records. New records
    # store the location as free text in location_name.
    location_id = Column(String, ForeignKey("locations.id"), nullable=True)
    location_name = Column(String, nullable=True)

    criticality = Column(String, nullable=False)
    operational_status = Column(String, nullable=False)
    administrative_status = Column(String, nullable=True)

    # Información institucional del inventario
    maintenance_frequency_months = Column(Integer, nullable=True)
    invima_registration = Column(String, nullable=True)
    invima_risk_class = Column(String, nullable=True)
    requires_calibration = Column(Boolean, default=False, nullable=False)
    preventive_performer = Column(String, nullable=True)
    preventive_performer_name = Column(String, nullable=True)
    ownership = Column(String, nullable=False)
    contract_reference = Column(String, nullable=True)

    acquisition_date = Column(Date, nullable=True)
    warranty_end_date = Column(Date, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    equipment_type = relationship("EquipmentType", lazy="joined")
    headquarter = relationship("Headquarter", lazy="joined")
    service = relationship("Service", lazy="joined")
    location = relationship("Location", lazy="joined")
