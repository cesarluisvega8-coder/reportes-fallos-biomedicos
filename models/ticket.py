from sqlalchemy import Column, String, DateTime, Integer, Text, Float, ForeignKey
from sqlalchemy.sql import func

from core.database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)

    service_area = Column(String, nullable=False)
    equipment_name = Column(String, nullable=False)
    equipment_location = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    photo_url = Column(String, nullable=True)
    clinical_impact = Column(Integer, nullable=False)
    operational_status = Column(String, nullable=False)
    patient_incident = Column(String, nullable=False)
    staff_incident = Column(String, nullable=False)

    priority = Column(Integer, nullable=True)
    status = Column(String, default="abierto", nullable=False)
    assigned_to = Column(String, nullable=True)
    brand = Column(String, nullable=True)
    model = Column(String, nullable=True)
    serial_number = Column(String, nullable=True)
    inventory_number = Column(String, nullable=True)
    technical_diagnosis = Column(Text, nullable=True)
    observations = Column(Text, nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    response_time = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
