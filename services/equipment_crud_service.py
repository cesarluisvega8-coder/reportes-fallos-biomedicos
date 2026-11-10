import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.equipment import Equipment
from schemas.equipment import EquipmentCreate, EquipmentUpdate


async def create_equipment(db: AsyncSession, data: EquipmentCreate) -> Equipment:
    equipment = Equipment(id=str(uuid.uuid4()), **data.model_dump())
    db.add(equipment)
    await db.commit()
    await db.refresh(equipment)
    return equipment


async def get_equipment(db: AsyncSession, equipment_id: str) -> Equipment | None:
    result = await db.execute(select(Equipment).where(Equipment.id == equipment_id))
    return result.scalar_one_or_none()


async def get_equipment_by_public_identifier(
    db: AsyncSession, public_identifier: str
) -> Equipment | None:
    result = await db.execute(
        select(Equipment).where(Equipment.public_identifier == public_identifier)
    )
    return result.scalar_one_or_none()


async def get_equipments(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
    search: str | None = None,
):
    query = select(Equipment)

    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            (Equipment.name.ilike(pattern))
            | (Equipment.internal_code.ilike(pattern))
            | (Equipment.public_identifier.ilike(pattern))
            | (Equipment.model.ilike(pattern))
            | (Equipment.manufacturer.ilike(pattern))
        )

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Equipment.created_at.desc()).offset(skip).limit(limit)
    )
    items = result.scalars().all()
    return items, total


async def update_equipment(
    db: AsyncSession, equipment_id: str, data: EquipmentUpdate
) -> Equipment | None:
    equipment = await get_equipment(db, equipment_id)
    if not equipment:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(equipment, field, value)

    await db.commit()
    await db.refresh(equipment)
    return equipment
