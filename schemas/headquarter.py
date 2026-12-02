from datetime import datetime

from pydantic import BaseModel, ConfigDict


class HeadquarterBase(BaseModel):
    name: str
    is_active: bool = True


class HeadquarterCreate(HeadquarterBase):
    pass


class HeadquarterUpdate(BaseModel):
    name: str | None = None
    is_active: bool | None = None


class HeadquarterResponse(HeadquarterBase):
    id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HeadquarterListResponse(BaseModel):
    items: list[HeadquarterResponse]
    total: int
    skip: int
    limit: int
