from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.staff_profile import StaffProfile
from schemas.staff_profile import StaffProfileCreate, StaffProfileUpdate


async def get_staff_profile_by_auth_user_id(
    db: AsyncSession, auth_user_id: UUID
) -> StaffProfile | None:
    result = await db.execute(
        select(StaffProfile).where(StaffProfile.auth_user_id == auth_user_id)
    )
    return result.scalar_one_or_none()


async def get_staff_profile(db: AsyncSession, profile_id: str) -> StaffProfile | None:
    result = await db.execute(
        select(StaffProfile).where(StaffProfile.id == profile_id)
    )
    return result.scalar_one_or_none()


async def get_staff_profiles(
    db: AsyncSession, skip: int = 0, limit: int = 100
) -> list[StaffProfile]:
    result = await db.execute(
        select(StaffProfile).order_by(StaffProfile.full_name).offset(skip).limit(limit)
    )
    return result.scalars().all()


async def create_staff_profile(
    db: AsyncSession, data: StaffProfileCreate
) -> StaffProfile:
    import uuid

    profile = StaffProfile(id=str(uuid.uuid4()), **data.model_dump())
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


async def update_staff_profile(
    db: AsyncSession, profile_id: str, data: StaffProfileUpdate
) -> StaffProfile | None:
    profile = await get_staff_profile(db, profile_id)
    if not profile:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)
    return profile
