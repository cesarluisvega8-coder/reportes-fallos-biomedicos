from sqlalchemy import Column, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class Location(Base):
    """Ubicaciones de la institución, vinculadas a una sede."""

    __tablename__ = "locations"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    headquarter_id = Column(String, ForeignKey("headquarters.id"), nullable=False)
    parent_location_id = Column(String, ForeignKey("locations.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    headquarter = relationship("Headquarter", lazy="joined")
