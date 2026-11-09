from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.sql import func

from core.database import Base


class TicketAttachment(Base):
    """Fotografías y archivos adjuntos a un ticket."""

    __tablename__ = "ticket_attachments"

    id = Column(String, primary_key=True)
    ticket_id = Column(String, ForeignKey("tickets.id"), nullable=False)
    storage_path = Column(String, nullable=False)
    file_name = Column(String, nullable=True)
    mime_type = Column(String, nullable=True)
    uploaded_by = Column(String, ForeignKey("app_users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
