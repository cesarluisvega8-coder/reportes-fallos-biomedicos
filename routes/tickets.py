from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from schemas.ticket import TicketDetailResponse, TicketListResponse, TicketResponse, TicketUpdate
from services.ticket_service import get_ticket, get_tickets, update_ticket

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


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


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket_endpoint(
    ticket_id: str, data: TicketUpdate, db: AsyncSession = Depends(get_db)
):
    ticket = await update_ticket(db, ticket_id, data)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket
