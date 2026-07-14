from pydantic import BaseModel
from datetime import datetime


class TicketCreate(BaseModel):
    user_id: str
    service_area: str
    equipment_name: str
    equipment_location: str
    description: str
    photo_url: str | None = None
    clinical_impact: int
    operational_status: str
    patient_incident: str
    staff_incident: str
    priority: int | None = None


class TicketUpdate(BaseModel):
    status: str | None = None
    priority: int | None = None
    assigned_to: str | None = None
    brand: str | None = None
    model: str | None = None
    serial_number: str | None = None
    inventory_number: str | None = None
    technical_diagnosis: str | None = None
    observations: str | None = None


class TicketResponse(BaseModel):
    id: str
    user_id: str
    service_area: str
    equipment_name: str
    equipment_location: str
    description: str
    photo_url: str | None
    clinical_impact: int
    operational_status: str
    patient_incident: str
    staff_incident: str
    priority: int | None
    status: str
    assigned_to: str | None
    brand: str | None
    model: str | None
    serial_number: str | None
    inventory_number: str | None
    technical_diagnosis: str | None
    observations: str | None
    closed_at: datetime | None
    response_time: float | None
    created_at: datetime

    class Config:
        from_attributes = True
