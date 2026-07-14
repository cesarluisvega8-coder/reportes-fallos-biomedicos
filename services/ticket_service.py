import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.ticket import Ticket
from schemas.ticket import TicketCreate, TicketUpdate


async def create_ticket(db: AsyncSession, data: TicketCreate) -> Ticket:
    ticket = Ticket(id=str(uuid.uuid4()), **data.model_dump())
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return ticket


async def get_ticket(db: AsyncSession, ticket_id: str) -> Ticket | None:
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    return result.scalar_one_or_none()


async def get_tickets(db: AsyncSession, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Ticket).offset(skip).limit(limit))
    return result.scalars().all()


async def update_ticket(db: AsyncSession, ticket_id: str, data: TicketUpdate) -> Ticket | None:
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ticket, field, value)

    if data.status == "cerrado" and not ticket.closed_at:
        ticket.closed_at = datetime.now(timezone.utc)
        if ticket.created_at:
            delta = ticket.closed_at - ticket.created_at
            ticket.response_time = round(delta.total_seconds() / 3600, 2)

    await db.commit()
    await db.refresh(ticket)
    return ticket
