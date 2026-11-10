from datetime import date

from pydantic import BaseModel, ConfigDict


class EquipmentDocumentTypeBase(BaseModel):
    name: str
    description: str | None = None
    requires_validity: bool = False
    requires_attachment: bool = True
    is_active: bool = True


class EquipmentDocumentTypeCreate(EquipmentDocumentTypeBase):
    pass


class EquipmentDocumentTypeUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    requires_validity: bool | None = None
    requires_attachment: bool | None = None
    is_active: bool | None = None


class EquipmentDocumentTypeResponse(EquipmentDocumentTypeBase):
    id: str

    model_config = ConfigDict(from_attributes=True)


class EquipmentDocumentRequirementBase(BaseModel):
    equipment_id: str
    document_type_id: str
    applicability: str = "required"
    notes: str | None = None


class EquipmentDocumentRequirementCreate(EquipmentDocumentRequirementBase):
    pass


class EquipmentDocumentRequirementUpdate(BaseModel):
    applicability: str | None = None
    notes: str | None = None


class EquipmentDocumentRequirementResponse(EquipmentDocumentRequirementBase):
    id: str

    model_config = ConfigDict(from_attributes=True)


class EquipmentDocumentBase(BaseModel):
    equipment_id: str
    document_type_id: str
    title: str | None = None
    storage_path: str
    file_name: str | None = None
    mime_type: str | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    version: str | None = None
    notes: str | None = None
    service_order_id: str | None = None


class EquipmentDocumentCreate(EquipmentDocumentBase):
    uploaded_by: str | None = None


class EquipmentDocumentUpdate(BaseModel):
    title: str | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    version: str | None = None
    notes: str | None = None


class EquipmentDocumentResponse(EquipmentDocumentBase):
    id: str
    uploaded_by: str | None = None
    created_at: str | None = None
    updated_at: str | None = None

    model_config = ConfigDict(from_attributes=True)
