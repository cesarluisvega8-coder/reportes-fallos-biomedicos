from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceOrderPhaseBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, name: str) -> str:
        name = name.strip()
        if len(name) < 2:
            raise ValueError("El nombre de la fase debe tener al menos dos caracteres")
        return name


class ServiceOrderPhaseCreate(ServiceOrderPhaseBase):
    expected_current_phase_id: str | None = None


class ServiceOrderPhaseUpdate(ServiceOrderPhaseBase):
    pass


class ServiceOrderPhaseResponse(BaseModel):
    id: str
    service_order_id: str
    name: str
    notes: str | None
    started_at: datetime
    ended_at: datetime | None
    changed_by: str | None

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderPhaseListResponse(BaseModel):
    items: list[ServiceOrderPhaseResponse]
    total: int
