from datetime import datetime

from pydantic import BaseModel

from schemas.equipment import EquipmentResponse
from schemas.location import LocationResponse
from schemas.service import ServiceResponse
from schemas.user import AppUserResponse


class TicketCreate(BaseModel):
    ticket_number: str | None = None  # Se genera automaticamente en el servicio
    equipment_id: str | None = None
    reported_by: str | None = None
    service_id: str | None = None
    service_name_at_report: str | None = None
    location_id: str | None = None
    location_name_at_report: str | None = None
    equipment_description: str | None = None
    description: str
    clinical_impact: int
    operational_status: str | None = None
    photo_url: str | None = None


class TicketUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    assigned_to: str | None = None
    equipment_id: str | None = None
    technical_diagnosis: str | None = None
    observations: str | None = None


class TicketResponse(BaseModel):
    id: str
    ticket_number: str
    equipment_id: str | None
    reported_by: str | None
    service_id: str | None
    service_name_at_report: str | None
    location_id: str | None
    location_name_at_report: str | None
    equipment_description: str | None
    description: str
    clinical_impact: int
    operational_status: str | None
    photo_url: str | None
    status: str
    priority: str | None
    assigned_to: str | None
    technical_diagnosis: str | None
    observations: str | None
    closed_at: datetime | None
    response_time_hours: float | None
    created_at: datetime

    class Config:
        from_attributes = True


class TicketDetailResponse(TicketResponse):
    """Ticket con sus relaciones completas para la ficha/detalle."""

    reporter: AppUserResponse | None = None
    equipment: EquipmentResponse | None = None
    service: ServiceResponse | None = None
    location: LocationResponse | None = None


class TicketListResponse(BaseModel):
    """Respuesta paginada de tickets para el portal."""

    items: list[TicketResponse]
    total: int
    skip: int
    limit: int
