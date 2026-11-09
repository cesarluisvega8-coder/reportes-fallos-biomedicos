import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.equipment import Equipment
from models.equipment_assignment import EquipmentAssignment
from models.service import Service
from models.location import Location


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


async def get_equipment_assignment_details(db: AsyncSession, public_identifier: str) -> dict | None:
    """Busca un equipo por QR y retorna sus datos junto con servicio/ubicacion vigentes."""
    result = await db.execute(
        select(
            Equipment.id.label("equipment_id"),
            Equipment.name.label("equipment_name"),
            Equipment.public_identifier,
            EquipmentAssignment.service_id,
            EquipmentAssignment.location_id,
            Service.name.label("service_name"),
            Location.name.label("location_name"),
        )
        .select_from(Equipment)
        .outerjoin(
            EquipmentAssignment,
            (EquipmentAssignment.equipment_id == Equipment.id)
            & (EquipmentAssignment.ended_at.is_(None)),
        )
        .outerjoin(Service, Service.id == EquipmentAssignment.service_id)
        .outerjoin(Location, Location.id == EquipmentAssignment.location_id)
        .where(Equipment.public_identifier == public_identifier)
        .where(Equipment.is_active == True)
    )
    row = result.mappings().one_or_none()
    if not row:
        return None
    return dict(row)
