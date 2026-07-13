import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User
from schemas.user import UserCreate


async def get_user_by_phone(db: AsyncSession, phone_number: str) -> User | None:
    result = await db.execute(select(User).where(User.phone_number == phone_number))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, data: UserCreate) -> User:
    user = User(id=str(uuid.uuid4()), **data.model_dump())
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def get_or_create_user(db: AsyncSession, phone_number: str) -> User:
    user = await get_user_by_phone(db, phone_number)
    if not user:
        user = await create_user(db, UserCreate(phone_number=phone_number))
    return user
