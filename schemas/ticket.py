from datetime import datetime

from pydantic import BaseModel

from schemas.equipment import EquipmentResponse, EquipmentWithRelationsResponse
from schemas.location import LocationResponse
from schemas.service_order import OrderType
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
    priority: str | None = None
    report_type: OrderType | None = "corrective"
    created_by_staff_profile_id: str | None = None


class TicketUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    assigned_to: str | None = None
    equipment_id: str | None = None
    technical_diagnosis: str | None = None
    observations: str | None = None


class TicketAccept(BaseModel):
    """Datos para aceptar un ticket y generar su orden de servicio."""

    order_type: OrderType = "corrective"
    priority: str | None = None
    assigned_to: str | None = None
    set_equipment_out_of_service: bool = False
    start_immediately: bool = False


class TicketReject(BaseModel):
    """Datos para rechazar un ticket."""

    reason: str
    notes: str | None = None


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
    report_type: str | None = None
    status: str
    priority: str | None
    assigned_to: str | None
    technical_diagnosis: str | None
    observations: str | None
    rejection_reason: str | None
    rejection_notes: str | None
    accepted_at: datetime | None
    rejected_at: datetime | None
    closed_at: datetime | None
    response_time_hours: float | None
    created_by_staff_profile_id: str | None = None
    created_at: datetime

    # Relaciones para listados y detalle
    reporter: AppUserResponse | None = None
    equipment: EquipmentWithRelationsResponse | None = None
    service: ServiceResponse | None = None
    location: LocationResponse | None = None

    class Config:
        from_attributes = True


class TicketDetailResponse(TicketResponse):
    """Ticket con sus relaciones completas para la ficha/detalle."""

    pass


class TicketListResponse(BaseModel):
    """Respuesta paginada de tickets para el portal."""

    items: list[TicketResponse]
    total: int
    skip: int
    limit: int
