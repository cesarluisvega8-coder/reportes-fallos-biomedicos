from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from services.ticket_service import get_tickets, get_ticket, update_ticket
from schemas.ticket import TicketUpdate, TicketResponse

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.get("/", response_model=list[TicketResponse])
async def list_tickets(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    return await get_tickets(db, skip=skip, limit=limit)


@router.get("/{ticket_id}", response_model=TicketResponse)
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
