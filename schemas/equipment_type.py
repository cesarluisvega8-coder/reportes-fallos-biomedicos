from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EquipmentTypeBase(BaseModel):
    name: str
    prefix: str = Field(..., min_length=2, max_length=10)
    next_sequence: int = 1
    is_active: bool = True


class EquipmentTypeCreate(EquipmentTypeBase):
    pass


class EquipmentTypeUpdate(BaseModel):
    name: str | None = None
    prefix: str | None = Field(None, min_length=2, max_length=10)
    next_sequence: int | None = None
    is_active: bool | None = None


class EquipmentTypeResponse(EquipmentTypeBase):
    id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EquipmentTypeListResponse(BaseModel):
    items: list[EquipmentTypeResponse]
    total: int
    skip: int
    limit: int
