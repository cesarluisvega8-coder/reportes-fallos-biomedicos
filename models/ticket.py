from sqlalchemy import Column, String, DateTime, Text, Float, ForeignKey, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String, primary_key=True)
    ticket_number = Column(String, unique=True, nullable=False)

    equipment_id = Column(String, ForeignKey("equipment.id"), nullable=True)
    reported_by = Column(String, ForeignKey("app_users.id"), nullable=True)

    service_id = Column(String, ForeignKey("services.id"), nullable=True)
    service_name_at_report = Column(String, nullable=True)

    location_id = Column(String, ForeignKey("locations.id"), nullable=True)
    location_name_at_report = Column(String, nullable=True)

    equipment_description = Column(String, nullable=True)
    description = Column(Text, nullable=False)

    clinical_impact = Column(Integer, nullable=False)
    operational_status = Column(String, nullable=True)
    photo_url = Column(String, nullable=True)
    report_type = Column(String, default="corrective", nullable=True)

    status = Column(String, default="ABIERTO", nullable=False)
    priority = Column(String, nullable=True)
    assigned_to = Column(String, ForeignKey("app_users.id"), nullable=True)

    technical_diagnosis = Column(Text, nullable=True)
    observations = Column(Text, nullable=True)

    # Aceptación / rechazo de la solicitud
    rejection_reason = Column(String, nullable=True)
    rejection_notes = Column(Text, nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    rejected_at = Column(DateTime(timezone=True), nullable=True)

    # Seguimiento de creación desde el portal
    created_by_staff_profile_id = Column(String, ForeignKey("staff_profiles.id"), nullable=True)

    closed_at = Column(DateTime(timezone=True), nullable=True)
    response_time_hours = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    reporter = relationship("AppUser", foreign_keys=[reported_by])
    assignee = relationship("AppUser", foreign_keys=[assigned_to])
    equipment = relationship("Equipment")
    service = relationship("Service")
    location = relationship("Location")
    created_by_staff_profile = relationship("StaffProfile", foreign_keys=[created_by_staff_profile_id])
