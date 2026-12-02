from sqlalchemy import Column, String, DateTime, Text, Date, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class EquipmentDocument(Base):
    """Documento adjunto a la ficha de un equipo."""

    __tablename__ = "equipment_documents"

    id = Column(String, primary_key=True)
    equipment_id = Column(String, ForeignKey("equipment.id", ondelete="RESTRICT"), nullable=False)
    document_type_id = Column(String, ForeignKey("equipment_document_types.id", ondelete="RESTRICT"), nullable=False)
    title = Column(String, nullable=True)
    storage_path = Column(String, nullable=False)
    file_name = Column(String, nullable=True)
    mime_type = Column(String, nullable=True)
    issue_date = Column(Date, nullable=True)
    expiry_date = Column(Date, nullable=True)
    version = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    service_order_id = Column(String, ForeignKey("service_orders.id", ondelete="SET NULL"), nullable=True)
    uploaded_by = Column(String, ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    equipment = relationship("Equipment")
    document_type = relationship("EquipmentDocumentType")

    @staticmethod
    def storage_key_for(document_id: str, service_order_id: str | None) -> str:
        folder = "service-orders" if service_order_id else "equipment-documents"
        return f"{folder}/{document_id}"

    @property
    def has_managed_file(self) -> bool:
        return self.storage_path == self.storage_key_for(self.id, self.service_order_id)
