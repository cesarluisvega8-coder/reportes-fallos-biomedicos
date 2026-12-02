import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.service import Service
from schemas.service import ServiceCreate, ServiceUpdate


async def create_service(db: AsyncSession, data: ServiceCreate) -> Service:
    service = Service(id=str(uuid.uuid4()), **data.model_dump())
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


async def get_service(db: AsyncSession, service_id: str) -> Service | None:
    result = await db.execute(select(Service).where(Service.id == service_id))
    return result.scalar_one_or_none()


async def get_services(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    headquarter_id: str | None = None,
    is_active: bool | None = None,
):
    query = select(Service)
    if headquarter_id:
        query = query.where(Service.headquarter_id == headquarter_id)
    if is_active is not None:
        query = query.where(Service.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Service.headquarter_id, Service.name).offset(skip).limit(limit)
    )
    return result.scalars().all(), total


async def update_service(
    db: AsyncSession, service_id: str, data: ServiceUpdate
) -> Service | None:
    service = await get_service(db, service_id)
    if not service:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(service, field, value)

    await db.commit()
    await db.refresh(service)
    return service


async def delete_service(db: AsyncSession, service_id: str) -> bool:
    service = await get_service(db, service_id)
    if not service:
        return False

    service.is_active = False
    await db.commit()
    return True
