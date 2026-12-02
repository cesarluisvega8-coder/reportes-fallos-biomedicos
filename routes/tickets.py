from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from httpx import HTTPError
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import CurrentUser, get_current_user, require_technician_or_higher
from core.config import settings
from core.database import get_db
from schemas.service_order import (
    ServiceOrderListResponse,
    ServiceOrderResponse,
)
from schemas.ticket import (
    TicketAccept,
    TicketCreate,
    TicketDetailResponse,
    TicketListResponse,
    TicketReject,
    TicketResponse,
    TicketUpdate,
)
from services.equipment_file_service import get_service_orders_by_ticket
from services.equipment_service import get_equipment
from services.storage_service import download_private_object, whatsapp_photo_object_key
from services.ticket_service import (
    accept_ticket,
    create_ticket,
    get_ticket,
    get_tickets,
    reject_ticket,
    update_ticket,
)

router = APIRouter(
    prefix="/api/tickets",
    tags=["tickets"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=TicketListResponse)
async def list_tickets(
    skip: int = 0,
    limit: int = Query(100, le=500),
    status: list[str] | None = Query(None),
    priority: str | None = None,
    equipment_id: str | None = None,
    service_id: str | None = None,
    reported_by: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_tickets(
        db,
        skip=skip,
        limit=limit,
        status=status,
        priority=priority,
        equipment_id=equipment_id,
        service_id=service_id,
        reported_by=reported_by,
        created_from=created_from,
        created_to=created_to,
        search=search,
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=TicketResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_ticket_endpoint(
    data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Crea una solicitud de servicio desde el portal (biomédica/técnico)."""
    create_data = data.model_dump(exclude={"created_by_staff_profile_id"})
    create_data["created_by_staff_profile_id"] = current_user.staff_profile_id

    if data.equipment_id:
        equipment = await get_equipment(db, data.equipment_id)
        if equipment:
            if not create_data.get("service_id"):
                create_data["service_id"] = equipment.service_id
            if not create_data.get("service_name_at_report"):
                create_data["service_name_at_report"] = equipment.service.name if equipment.service else None
            if not create_data.get("location_name_at_report"):
                create_data["location_name_at_report"] = equipment.location_name
            if not create_data.get("equipment_description"):
                create_data["equipment_description"] = equipment.name

    ticket = await create_ticket(db, TicketCreate(**create_data))
    await db.refresh(ticket)

    # Recargar con relaciones para la respuesta
    ticket = await get_ticket(db, ticket.id)
    if not ticket:
        raise HTTPException(status_code=500, detail="Error al recuperar el ticket creado")
    return ticket


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
async def read_ticket(ticket_id: str, db: AsyncSession = Depends(get_db)):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket


@router.get("/{ticket_id}/whatsapp-photo", response_class=Response)
async def read_ticket_whatsapp_photo(ticket_id: str, db: AsyncSession = Depends(get_db)):
    ticket = await get_ticket(db, ticket_id)
    key = whatsapp_photo_object_key(ticket.photo_url) if ticket else None
    if not key:
        raise HTTPException(status_code=404, detail="La solicitud no tiene una foto de WhatsApp disponible")
    try:
        content = await download_private_object(settings.supabase_storage_bucket, key)
    except (HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="No se pudo recuperar la foto de WhatsApp") from exc
    if content.startswith(b"\xff\xd8\xff"):
        media_type = "image/jpeg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        media_type = "image/png"
    else:
        raise HTTPException(status_code=415, detail="Formato de foto no compatible")
    return Response(content, media_type=media_type, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_ticket_endpoint(
    ticket_id: str, data: TicketUpdate, db: AsyncSession = Depends(get_db)
):
    ticket = await update_ticket(db, ticket_id, data)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket


@router.post(
    "/{ticket_id}/accept",
    response_model=ServiceOrderResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def accept_ticket_endpoint(
    ticket_id: str,
    data: TicketAccept,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    try:
        _, order = await accept_ticket(
            db, ticket_id, data, accepted_by=current_user.staff_profile_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return order


@router.post(
    "/{ticket_id}/reject",
    response_model=TicketResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def reject_ticket_endpoint(
    ticket_id: str,
    data: TicketReject,
    db: AsyncSession = Depends(get_db),
):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    try:
        ticket = await reject_ticket(db, ticket_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ticket


@router.get(
    "/{ticket_id}/service-orders",
    response_model=ServiceOrderListResponse,
)
async def list_service_orders_by_ticket(
    ticket_id: str, db: AsyncSession = Depends(get_db)
):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    items = await get_service_orders_by_ticket(db, ticket_id)
    return {"items": items, "total": len(items), "skip": 0, "limit": len(items)}
