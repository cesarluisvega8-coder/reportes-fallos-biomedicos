from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LocationBase(BaseModel):
    name: str
    headquarter_id: str
    parent_location_id: str | None = None
    is_active: bool = True


class LocationCreate(LocationBase):
    pass


class LocationUpdate(BaseModel):
    name: str | None = None
    headquarter_id: str | None = None
    parent_location_id: str | None = None
    is_active: bool | None = None


class LocationResponse(LocationBase):
    id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LocationListResponse(BaseModel):
    items: list[LocationResponse]
    total: int
    skip: int
    limit: int


class LocationWithHeadquarterResponse(LocationResponse):
    headquarter: "HeadquarterResponse | None" = None

    model_config = ConfigDict(from_attributes=True)


from schemas.headquarter import HeadquarterResponse

LocationWithHeadquarterResponse.model_rebuild()
