from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.equipment import Equipment
from models.equipment_assignment import EquipmentAssignment
from models.service import Service
from models.location import Location


async def get_equipment(db: AsyncSession, equipment_id: str) -> Equipment | None:
    """Devuelve un equipo por su ID con su servicio."""
    from sqlalchemy.orm import joinedload

    result = await db.execute(
        select(Equipment)
        .options(joinedload(Equipment.service))
        .where(Equipment.id == equipment_id)
    )
    return result.scalar_one_or_none()


async def find_equipment_by_public_id(db: AsyncSession, public_identifier: str) -> Equipment | None:
    """Busca un equipo activo por su identificador público (QR)."""
    result = await db.execute(
        select(Equipment)
        .where(Equipment.public_identifier == public_identifier)
        .where(Equipment.is_active == True)
    )
    return result.scalar_one_or_none()


async def get_current_assignment(db: AsyncSession, equipment_id: str) -> EquipmentAssignment | None:
    """Devuelve la asignación vigente de un equipo, si existe."""
    result = await db.execute(
        select(EquipmentAssignment)
        .where(EquipmentAssignment.equipment_id == equipment_id)
        .where(EquipmentAssignment.ended_at.is_(None))
    )
    return result.scalar_one_or_none()


async def get_equipment_assignment_details(db: AsyncSession, internal_code: str) -> dict | None:
    """Busca por código interno y devuelve el servicio y ubicación vigentes.

    Usa los campos directos del equipo; la asignación vigente se mantiene sincronizada.
    """
    result = await db.execute(
        select(
            Equipment.id.label("equipment_id"),
            Equipment.name.label("equipment_name"),
            Equipment.internal_code,
            Equipment.service_id,
            Equipment.location_id,
            Service.name.label("service_name"),
            func.coalesce(Equipment.location_name, Location.name).label("location_name"),
        )
        .select_from(Equipment)
        .outerjoin(Service, Service.id == Equipment.service_id)
        .outerjoin(Location, Location.id == Equipment.location_id)
        .where(Equipment.internal_code == internal_code)
        .where(Equipment.is_active == True)
    )
    row = result.mappings().one_or_none()
    if not row:
        return None
    return dict(row)
