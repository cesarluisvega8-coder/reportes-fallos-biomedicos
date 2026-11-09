from sqlalchemy import Column, String, DateTime, Text, Boolean, Date
from sqlalchemy.sql import func

from core.database import Base


class Equipment(Base):
    """Identidad permanente de un equipo biomédico."""

    __tablename__ = "equipment"

    id = Column(String, primary_key=True)
    internal_code = Column(String, unique=True, nullable=False)
    public_identifier = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)

    equipment_type = Column(String, nullable=True)
    manufacturer = Column(String, nullable=True)
    model = Column(String, nullable=True)
    serial_number = Column(String, nullable=True)
    inventory_number = Column(String, nullable=True)

    risk_class = Column(String, nullable=True)
    operational_status = Column(String, nullable=True)
    administrative_status = Column(String, nullable=True)

    acquisition_date = Column(Date, nullable=True)
    warranty_end_date = Column(Date, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
