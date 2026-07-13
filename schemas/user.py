from pydantic import BaseModel
from datetime import datetime


class UserCreate(BaseModel):
    phone_number: str
    name: str | None = None
    role: str | None = None


class UserResponse(BaseModel):
    id: str
    phone_number: str
    name: str | None
    role: str | None
    created_at: datetime

    class Config:
        from_attributes = True
