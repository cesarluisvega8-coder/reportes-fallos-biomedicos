from pydantic import BaseModel
from datetime import date, datetime


class EquipmentCreate(BaseModel):
    internal_code: str
    public_identifier: str
    name: str
    equipment_type: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    inventory_number: str | None = None
    risk_class: str | None = None
    operational_status: str | None = None
    administrative_status: str | None = None
    acquisition_date: date | None = None
    warranty_end_date: date | None = None


class EquipmentResponse(BaseModel):
    id: str
    internal_code: str
    public_identifier: str
    name: str
    equipment_type: str | None
    manufacturer: str | None
    model: str | None
    serial_number: str | None
    inventory_number: str | None
    risk_class: str | None
    operational_status: str | None
    administrative_status: str | None
    acquisition_date: date | None
    warranty_end_date: date | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
