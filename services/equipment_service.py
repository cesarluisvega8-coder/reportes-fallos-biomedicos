import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.equipment import Equipment
from models.equipment_assignment import EquipmentAssignment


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
