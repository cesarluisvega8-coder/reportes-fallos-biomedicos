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
from schemas.ticket import TicketAccept, TicketCreate, TicketReject, TicketUpdate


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
    status: str | list[str] | None = None,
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
        if isinstance(status, str):
            status = [status]
        normalized = [s.strip().upper() for s in status]
        query = query.where(Ticket.status.in_(normalized))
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
            joinedload(Ticket.equipment).joinedload(Equipment.service),
            joinedload(Ticket.equipment).joinedload(Equipment.headquarter),
            joinedload(Ticket.equipment).joinedload(Equipment.location),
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
            joinedload(Ticket.equipment).joinedload(Equipment.service),
            joinedload(Ticket.equipment).joinedload(Equipment.headquarter),
            joinedload(Ticket.equipment).joinedload(Equipment.location),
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

    await db.commit()
    await db.refresh(ticket)
    return ticket


def _calc_response_time_hours(ticket: Ticket, reference_time: datetime) -> float | None:
    if not ticket.created_at:
        return None
    delta = reference_time - ticket.created_at
    return round(delta.total_seconds() / 3600, 2)


async def accept_ticket(
    db: AsyncSession,
    ticket_id: str,
    data: TicketAccept,
    accepted_by: str | None = None,
) -> tuple[Ticket, "ServiceOrder"]:
    """Acepta un ticket, calcula su tiempo de respuesta y crea su orden de servicio."""
    from schemas.service_order import ServiceOrderFromTicketCreate
    from services.equipment_file_service import create_service_order_from_ticket

    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise ValueError("Ticket no encontrado")

    if ticket.status and ticket.status.upper() != "ABIERTO":
        raise ValueError("Solo se pueden aceptar tickets ABIERTOS")

    now = datetime.now(timezone.utc)
    ticket.status = "EN_PROGRESO"
    ticket.accepted_at = now
    ticket.response_time_hours = _calc_response_time_hours(ticket, now)

    order_data = ServiceOrderFromTicketCreate(
        order_type=data.order_type,
        equipment_id=ticket.equipment_id,
        priority=data.priority or ticket.priority,
        assigned_to=data.assigned_to,
        set_equipment_out_of_service=data.set_equipment_out_of_service,
    )

    order = await create_service_order_from_ticket(
        db,
        ticket_id,
        order_data,
        ticket_equipment_id=ticket.equipment_id,
        created_by=accepted_by,
    )

    if data.start_immediately:
        from services.equipment_file_service import start_service_order

        order = await start_service_order(db, order.id, started_by=accepted_by)

    await db.commit()
    await db.refresh(ticket)

    # Recargar la orden con relaciones para evitar lazy-load en la respuesta
    from services.equipment_file_service import get_service_order

    order = await get_service_order(db, order.id)
    if not order:
        raise ValueError("Error al recuperar la orden de servicio creada")

    return ticket, order


async def reject_ticket(
    db: AsyncSession, ticket_id: str, data: TicketReject
) -> Ticket:
    """Rechaza un ticket y registra el motivo."""
    ticket = await get_ticket(db, ticket_id)
    if not ticket:
        raise ValueError("Ticket no encontrado")

    if ticket.status and ticket.status.upper() != "ABIERTO":
        raise ValueError("Solo se pueden rechazar tickets ABIERTOS")

    valid_reasons = {
        "equipo_erroneo",
        "sin_falla",
        "no_corresponde_servicio",
        "duplicada",
        "otro",
    }
    if data.reason not in valid_reasons:
        raise ValueError("Motivo de rechazo no válido")

    now = datetime.now(timezone.utc)
    ticket.status = "RECHAZADO"
    ticket.rejection_reason = data.reason
    ticket.rejection_notes = data.notes
    ticket.rejected_at = now
    ticket.response_time_hours = _calc_response_time_hours(ticket, now)

    await db.commit()
    await db.refresh(ticket)
    return ticket
