from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ServiceBase(BaseModel):
    name: str
    headquarter_id: str
    is_active: bool = True


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    name: str | None = None
    headquarter_id: str | None = None
    is_active: bool | None = None


class ServiceResponse(ServiceBase):
    id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ServiceListResponse(BaseModel):
    items: list[ServiceResponse]
    total: int
    skip: int
    limit: int


class ServiceWithHeadquarterResponse(ServiceResponse):
    headquarter: "HeadquarterResponse | None" = None

    model_config = ConfigDict(from_attributes=True)


from schemas.headquarter import HeadquarterResponse

ServiceWithHeadquarterResponse.model_rebuild()
