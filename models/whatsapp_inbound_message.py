from sqlalchemy import Column, String, DateTime
from sqlalchemy.sql import func

from core.database import Base


class WhatsAppInboundMessage(Base):
    """Registro de mensajes de WhatsApp ya procesados. Evita duplicados."""

    __tablename__ = "whatsapp_inbound_messages"

    id = Column(String, primary_key=True)
    whatsapp_message_id = Column(String, unique=True, nullable=False, index=True)
    whatsapp_number = Column(String, nullable=False)
    message_type = Column(String, nullable=False)
    processed_at = Column(DateTime(timezone=True), server_default=func.now())
