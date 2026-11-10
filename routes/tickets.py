from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_technician_or_higher
from core.database import get_db
from schemas.service_order import (
    ServiceOrderFromTicketCreate,
    ServiceOrderListResponse,
    ServiceOrderResponse,
)
from schemas.ticket import TicketDetailResponse, TicketListResponse, TicketResponse, TicketUpdate
from services.equipment_file_service import (
    create_service_order_from_ticket,
    get_service_orders_by_ticket,
)
from services.ticket_service import get_ticket, get_tickets, update_ticket

router = APIRouter(
    prefix="/api/tickets",
    tags=["tickets"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=TicketListResponse)
async def list_tickets(
    skip: int = 0,
    limit: int = Query(100, le=500),
    status: str | None = None,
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


@router.get("/{ticket_id}", response_model=TicketDetailResponse)
async def read_ticket(ticket_id: str, db: AsyncSession = Depends(get_db)):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket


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
    "/{ticket_id}/service-orders",
    response_model=ServiceOrderResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_service_order_from_ticket_endpoint(
    ticket_id: str,
    data: ServiceOrderFromTicketCreate,
    db: AsyncSession = Depends(get_db),
):
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    if data.equipment_id and ticket.equipment_id and data.equipment_id != ticket.equipment_id:
        raise HTTPException(
            status_code=400,
            detail="El equipo de la orden no coincide con el equipo del ticket",
        )

    try:
        order = await create_service_order_from_ticket(
            db, ticket_id, data, ticket_equipment_id=ticket.equipment_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Al crear una orden de servicio, mover el ticket a EN_PROGRESO si aun esta ABIERTO
    if ticket.status and ticket.status.upper() == "ABIERTO":
        await update_ticket(db, ticket_id, TicketUpdate(status="EN_PROGRESO"))

    return order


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
