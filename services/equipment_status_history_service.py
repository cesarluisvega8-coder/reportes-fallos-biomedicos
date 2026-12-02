import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.equipment import Equipment
from models.equipment_status_history import EquipmentStatusHistory
from schemas.equipment_status_history import EquipmentStatusHistoryCreate


async def record_equipment_status_change(
    db: AsyncSession,
    equipment_id: str,
    new_status: str,
    changed_by: str | None = None,
    service_order_id: str | None = None,
    notes: str | None = None,
) -> EquipmentStatusHistory:
    """Registra un cambio de estado operativo del equipo."""
    equipment = await db.get(Equipment, equipment_id)
    if not equipment:
        raise ValueError("Equipo no encontrado")

    previous_status = equipment.operational_status

    event = EquipmentStatusHistory(
        id=str(uuid.uuid4()),
        equipment_id=equipment_id,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=changed_by,
        service_order_id=service_order_id,
        notes=notes,
    )
    db.add(event)

    equipment.operational_status = new_status
    await db.flush()

    return event


async def get_equipment_status_history(
    db: AsyncSession, equipment_id: str, limit: int = 100
) -> list[EquipmentStatusHistory]:
    result = await db.execute(
        select(EquipmentStatusHistory)
        .options(
            joinedload(EquipmentStatusHistory.changed_by_profile),
            joinedload(EquipmentStatusHistory.service_order),
        )
        .where(EquipmentStatusHistory.equipment_id == equipment_id)
        .order_by(EquipmentStatusHistory.changed_at.desc())
        .limit(limit)
    )
    return result.scalars().all()


async def get_current_downtime_event(
    db: AsyncSession, equipment_id: str
) -> EquipmentStatusHistory | None:
    """Devuelve el evento de fuera de servicio más reciente sin cierre posterior."""
    result = await db.execute(
        select(EquipmentStatusHistory)
        .where(
            EquipmentStatusHistory.equipment_id == equipment_id,
            EquipmentStatusHistory.new_status == "fuera_de_servicio",
        )
        .order_by(EquipmentStatusHistory.changed_at.desc())
        .limit(1)
    )
    latest_downtime = result.scalar_one_or_none()
    if not latest_downtime:
        return None

    result = await db.execute(
        select(EquipmentStatusHistory)
        .where(
            EquipmentStatusHistory.equipment_id == equipment_id,
            EquipmentStatusHistory.changed_at > latest_downtime.changed_at,
        )
        .order_by(EquipmentStatusHistory.changed_at.asc())
        .limit(1)
    )
    newer_event = result.scalar_one_or_none()
    if newer_event:
        return None

    return latest_downtime


async def get_downtime_history(
    db: AsyncSession, equipment_id: str, limit: int = 100
) -> list[EquipmentStatusHistory]:
    """Devuelve los eventos de parada (cambios a fuera_de_servicio) con duración.

    Carga todos los eventos del equipo para poder calcular, para cada parada,
    el tiempo hasta el siguiente cambio a 'operativo'.
    """
    result = await db.execute(
        select(EquipmentStatusHistory)
        .options(joinedload(EquipmentStatusHistory.service_order))
        .where(EquipmentStatusHistory.equipment_id == equipment_id)
        .order_by(EquipmentStatusHistory.changed_at.asc())
    )
    all_events = result.scalars().all()

    downtime_events = [e for e in all_events if e.new_status == "fuera_de_servicio"]

    for event in downtime_events:
        resolved = next(
            (
                e
                for e in all_events
                if e.changed_at > event.changed_at and e.new_status == "operativo"
            ),
            None,
        )
        if resolved:
            event.resolved_at = resolved.changed_at
            delta = resolved.changed_at - event.changed_at
            event.downtime_duration_hours = round(delta.total_seconds() / 3600, 2)
        else:
            event.resolved_at = None
            event.downtime_duration_hours = None

    # Más recientes primero
    downtime_events.reverse()
    return downtime_events[:limit]
