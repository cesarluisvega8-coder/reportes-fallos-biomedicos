from sqlalchemy import Column, String, DateTime, Boolean, Integer
from sqlalchemy.sql import func

from core.database import Base


class EquipmentType(Base):
    """Tipos de equipo biomédico con prefijo para código interno."""

    __tablename__ = "equipment_types"

    id = Column(String, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    prefix = Column(String, unique=True, nullable=False)
    next_sequence = Column(Integer, default=1, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
