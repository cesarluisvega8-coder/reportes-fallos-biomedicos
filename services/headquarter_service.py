import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.headquarter import Headquarter
from schemas.headquarter import HeadquarterCreate, HeadquarterUpdate


async def create_headquarter(db: AsyncSession, data: HeadquarterCreate) -> Headquarter:
    headquarter = Headquarter(id=str(uuid.uuid4()), **data.model_dump())
    db.add(headquarter)
    await db.commit()
    await db.refresh(headquarter)
    return headquarter


async def get_headquarter(db: AsyncSession, headquarter_id: str) -> Headquarter | None:
    result = await db.execute(select(Headquarter).where(Headquarter.id == headquarter_id))
    return result.scalar_one_or_none()


async def get_headquarters(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
):
    query = select(Headquarter)
    if is_active is not None:
        query = query.where(Headquarter.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Headquarter.name).offset(skip).limit(limit)
    )
    return result.scalars().all(), total


async def update_headquarter(
    db: AsyncSession, headquarter_id: str, data: HeadquarterUpdate
) -> Headquarter | None:
    headquarter = await get_headquarter(db, headquarter_id)
    if not headquarter:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(headquarter, field, value)

    await db.commit()
    await db.refresh(headquarter)
    return headquarter


async def delete_headquarter(db: AsyncSession, headquarter_id: str) -> bool:
    headquarter = await get_headquarter(db, headquarter_id)
    if not headquarter:
        return False

    headquarter.is_active = False
    await db.commit()
    return True
