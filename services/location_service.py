import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.location import Location
from schemas.location import LocationCreate, LocationUpdate


async def create_location(db: AsyncSession, data: LocationCreate) -> Location:
    location = Location(id=str(uuid.uuid4()), **data.model_dump())
    db.add(location)
    await db.commit()
    await db.refresh(location)
    return location


async def get_location(db: AsyncSession, location_id: str) -> Location | None:
    result = await db.execute(select(Location).where(Location.id == location_id))
    return result.scalar_one_or_none()


async def get_locations(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    headquarter_id: str | None = None,
    is_active: bool | None = None,
):
    query = select(Location)
    if headquarter_id:
        query = query.where(Location.headquarter_id == headquarter_id)
    if is_active is not None:
        query = query.where(Location.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Location.headquarter_id, Location.name).offset(skip).limit(limit)
    )
    return result.scalars().all(), total


async def update_location(
    db: AsyncSession, location_id: str, data: LocationUpdate
) -> Location | None:
    location = await get_location(db, location_id)
    if not location:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(location, field, value)

    await db.commit()
    await db.refresh(location)
    return location


async def delete_location(db: AsyncSession, location_id: str) -> bool:
    location = await get_location(db, location_id)
    if not location:
        return False

    location.is_active = False
    await db.commit()
    return True
