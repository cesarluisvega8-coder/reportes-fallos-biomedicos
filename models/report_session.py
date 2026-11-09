from sqlalchemy import Column, String, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func

from core.database import Base


class ReportSession(Base):
    """Estado persistente de una conversación de reporte por WhatsApp."""

    __tablename__ = "report_sessions"

    id = Column(String, primary_key=True)
    whatsapp_number = Column(String, nullable=False, index=True)
    app_user_id = Column(String, ForeignKey("app_users.id"), nullable=True)

    current_state = Column(String, nullable=False, default="IDLE")
    identification_source = Column(String, nullable=False, default="none")
    equipment_id = Column(String, ForeignKey("equipment.id"), nullable=True)

    temporary_data = Column(JSON, nullable=True, default=dict)
    session_status = Column(String, nullable=False, default="active")

    last_activity_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
