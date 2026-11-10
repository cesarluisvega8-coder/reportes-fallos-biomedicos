import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.user import AppUser
from models.equipment import Equipment
from models.location import Location
from models.service import Service
from models.ticket import Ticket
from schemas.ticket import TicketCreate, TicketUpdate


async def _generate_ticket_number(db: AsyncSession) -> str:
    """Genera un número legible de ticket: INC-AAAA-NNNNNN."""
    year = datetime.now(timezone.utc).year
    prefix = f"INC-{year}-"

    result = await db.execute(
        select(Ticket.ticket_number)
        .where(Ticket.ticket_number.like(f"{prefix}%"))
        .order_by(Ticket.ticket_number.desc())
        .limit(1)
    )
    last = result.scalar_one_or_none()

    if last:
        try:
            last_number = int(last.split("-")[-1])
        except ValueError:
            last_number = 0
    else:
        last_number = 0

    return f"{prefix}{last_number + 1:06d}"


async def create_ticket(db: AsyncSession, data: TicketCreate) -> Ticket:
    ticket_number = await _generate_ticket_number(db)
    ticket = Ticket(
        id=str(uuid.uuid4()),
        ticket_number=ticket_number,
        **data.model_dump(exclude={"ticket_number"}),
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return ticket


def _build_ticket_query(
    status: str | None = None,
    priority: str | None = None,
    equipment_id: str | None = None,
    service_id: str | None = None,
    reported_by: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    search: str | None = None,
):
    query = select(Ticket)

    if status:
        query = query.where(Ticket.status.ilike(status.strip()))
    if priority:
        query = query.where(Ticket.priority.ilike(priority.strip()))
    if equipment_id:
        query = query.where(Ticket.equipment_id == equipment_id)
    if service_id:
        query = query.where(Ticket.service_id == service_id)
    if reported_by:
        query = query.where(Ticket.reported_by == reported_by)
    if created_from:
        query = query.where(Ticket.created_at >= created_from)
    if created_to:
        query = query.where(Ticket.created_at <= created_to)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            (Ticket.ticket_number.ilike(pattern))
            | (Ticket.description.ilike(pattern))
            | (Ticket.equipment_description.ilike(pattern))
        )

    return query


async def get_ticket(db: AsyncSession, ticket_id: str) -> Ticket | None:
    result = await db.execute(
        select(Ticket)
        .options(
            joinedload(Ticket.reporter),
            joinedload(Ticket.equipment),
            joinedload(Ticket.service),
            joinedload(Ticket.location),
        )
        .where(Ticket.id == ticket_id)
    )
    return result.scalar_one_or_none()


async def get_tickets(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    status: str | None = None,
    priority: str | None = None,
    equipment_id: str | None = None,
    service_id: str | None = None,
    reported_by: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    search: str | None = None,
):
    query = _build_ticket_query(
        status=status,
        priority=priority,
        equipment_id=equipment_id,
        service_id=service_id,
        reported_by=reported_by,
        created_from=created_from,
        created_to=created_to,
        search=search,
    )

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Ticket.created_at.desc())
        .options(
            joinedload(Ticket.reporter),
            joinedload(Ticket.equipment),
            joinedload(Ticket.service),
            joinedload(Ticket.location),
        )
        .offset(skip)
        .limit(limit)
    )
    items = result.scalars().all()
    return items, total


async def update_ticket(db: AsyncSession, ticket_id: str, data: TicketUpdate) -> Ticket | None:
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ticket, field, value)

    if data.status and data.status.upper() == "CERRADO" and not ticket.closed_at:
        ticket.closed_at = datetime.now(timezone.utc)
        if ticket.created_at:
            delta = ticket.closed_at - ticket.created_at
            ticket.response_time_hours = round(delta.total_seconds() / 3600, 2)

    await db.commit()
    await db.refresh(ticket)
    return ticket
