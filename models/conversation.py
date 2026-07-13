from sqlalchemy import Column, String, DateTime, Text
from sqlalchemy.sql import func

from core.database import Base


class ConversationState(Base):
    __tablename__ = "conversation_states"

    id = Column(String, primary_key=True)
    phone_number = Column(String, unique=True, nullable=False, index=True)
    current_state = Column(String, nullable=False, default="IDLE")
    collected_data = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
