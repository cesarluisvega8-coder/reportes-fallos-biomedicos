from pydantic import BaseModel
from datetime import datetime


class AppUserCreate(BaseModel):
    phone_number: str
    full_name: str | None = None
    position: str | None = None


class AppUserUpdate(BaseModel):
    full_name: str | None = None
    position: str | None = None
    is_active: bool | None = None


class AppUserResponse(BaseModel):
    id: str
    phone_number: str
    full_name: str | None
    position: str | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
