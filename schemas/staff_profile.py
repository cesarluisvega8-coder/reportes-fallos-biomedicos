from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class StaffProfileBase(BaseModel):
    full_name: str
    position: str | None = None
    role: str = "technician"
    phone_number: str | None = None
    is_active: bool = True


class StaffProfileCreate(StaffProfileBase):
    auth_user_id: UUID


class StaffProfileUpdate(BaseModel):
    full_name: str | None = None
    position: str | None = None
    role: str | None = None
    phone_number: str | None = None
    is_active: bool | None = None


class StaffProfileResponse(StaffProfileBase):
    id: str
    auth_user_id: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class StaffProfileListResponse(BaseModel):
    items: list[StaffProfileResponse]
    total: int
