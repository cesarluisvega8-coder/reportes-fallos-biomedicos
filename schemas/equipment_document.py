from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from schemas.equipment import EquipmentResponse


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
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentDocumentTypeListResponse(BaseModel):
    items: list[EquipmentDocumentTypeResponse]
    total: int
    skip: int
    limit: int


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
    created_at: datetime
    updated_at: datetime | None = None

    equipment: EquipmentResponse | None = None
    document_type: EquipmentDocumentTypeResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentDocumentRequirementListResponse(BaseModel):
    items: list[EquipmentDocumentRequirementResponse]
    total: int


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
    has_managed_file: bool = False
    uploaded_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    equipment: EquipmentResponse | None = None
    document_type: EquipmentDocumentTypeResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentDocumentListResponse(BaseModel):
    items: list[EquipmentDocumentResponse]
    total: int
    skip: int
    limit: int
