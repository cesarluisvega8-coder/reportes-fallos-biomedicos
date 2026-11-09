import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import AppUser
from schemas.user import AppUserCreate


async def get_user_by_phone(db: AsyncSession, phone_number: str) -> AppUser | None:
    result = await db.execute(select(AppUser).where(AppUser.phone_number == phone_number))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, data: AppUserCreate) -> AppUser:
    user = AppUser(id=str(uuid.uuid4()), **data.model_dump())
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def get_or_create_user(db: AsyncSession, phone_number: str) -> AppUser:
    user = await get_user_by_phone(db, phone_number)
    if not user:
        user = await create_user(db, AppUserCreate(phone_number=phone_number))
    return user


async def update_user(db: AsyncSession, user: AppUser, data: AppUserUpdate) -> AppUser:
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return user
