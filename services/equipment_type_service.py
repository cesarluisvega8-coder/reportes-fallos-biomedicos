import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.equipment_type import EquipmentType
from schemas.equipment_type import EquipmentTypeCreate, EquipmentTypeUpdate


async def create_equipment_type(
    db: AsyncSession, data: EquipmentTypeCreate
) -> EquipmentType:
    equipment_type = EquipmentType(id=str(uuid.uuid4()), **data.model_dump())
    db.add(equipment_type)
    await db.commit()
    await db.refresh(equipment_type)
    return equipment_type


async def get_equipment_type(
    db: AsyncSession, equipment_type_id: str
) -> EquipmentType | None:
    result = await db.execute(
        select(EquipmentType).where(EquipmentType.id == equipment_type_id)
    )
    return result.scalar_one_or_none()


async def get_equipment_type_by_prefix(
    db: AsyncSession, prefix: str
) -> EquipmentType | None:
    result = await db.execute(
        select(EquipmentType).where(EquipmentType.prefix == prefix.upper().strip())
    )
    return result.scalar_one_or_none()


async def get_equipment_types(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
):
    query = select(EquipmentType)
    if is_active is not None:
        query = query.where(EquipmentType.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(EquipmentType.name).offset(skip).limit(limit)
    )
    return result.scalars().all(), total


async def update_equipment_type(
    db: AsyncSession, equipment_type_id: str, data: EquipmentTypeUpdate
) -> EquipmentType | None:
    equipment_type = await get_equipment_type(db, equipment_type_id)
    if not equipment_type:
        return None

    update_data = data.model_dump(exclude_unset=True)
    if "prefix" in update_data and update_data["prefix"]:
        update_data["prefix"] = update_data["prefix"].upper().strip()

    for field, value in update_data.items():
        setattr(equipment_type, field, value)

    await db.commit()
    await db.refresh(equipment_type)
    return equipment_type


async def delete_equipment_type(db: AsyncSession, equipment_type_id: str) -> bool:
    equipment_type = await get_equipment_type(db, equipment_type_id)
    if not equipment_type:
        return False

    equipment_type.is_active = False
    await db.commit()
    return True


async def get_next_internal_code(
    db: AsyncSession, equipment_type_id: str
) -> tuple[str, EquipmentType]:
    """Genera el siguiente código interno para un tipo de equipo.

    Usa SELECT FOR UPDATE para evitar códigos duplicados en creaciones concurrentes.
    """
    result = await db.execute(
        select(EquipmentType)
        .where(EquipmentType.id == equipment_type_id)
        .with_for_update()
    )
    equipment_type = result.scalar_one_or_none()
    if not equipment_type:
        raise ValueError("Tipo de equipo no encontrado")

    sequence = equipment_type.next_sequence
    internal_code = f"{equipment_type.prefix}-{sequence:03d}"

    equipment_type.next_sequence = sequence + 1
    await db.flush()

    return internal_code, equipment_type
