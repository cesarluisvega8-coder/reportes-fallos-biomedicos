from pydantic import BaseModel
from datetime import datetime


class ServiceCreate(BaseModel):
    name: str


class ServiceResponse(BaseModel):
    id: str
    name: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
