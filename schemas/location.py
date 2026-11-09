from pydantic import BaseModel
from datetime import datetime


class LocationCreate(BaseModel):
    name: str
    parent_location_id: str | None = None


class LocationResponse(BaseModel):
    id: str
    name: str
    parent_location_id: str | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
