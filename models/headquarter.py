from sqlalchemy import Column, String, DateTime, Boolean
from sqlalchemy.sql import func

from core.database import Base


class Headquarter(Base):
    """Sedes de la institución."""

    __tablename__ = "headquarters"

    id = Column(String, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
