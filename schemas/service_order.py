from datetime import date

from pydantic import BaseModel, ConfigDict


class ServiceOrderTaskBase(BaseModel):
    description: str
    is_completed: bool = False
    completed_at: str | None = None
    completed_by: str | None = None
    notes: str | None = None
    order_index: int = 0


class ServiceOrderTaskCreate(ServiceOrderTaskBase):
    pass


class ServiceOrderTaskUpdate(BaseModel):
    is_completed: bool | None = None
    notes: str | None = None


class ServiceOrderTaskResponse(ServiceOrderTaskBase):
    id: str

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderBase(BaseModel):
    equipment_id: str
    order_type: str
    source: str = "manual"
    ticket_id: str | None = None
    equipment_maintenance_plan_id: str | None = None
    status: str = "pending"
    scheduled_date: date | None = None
    started_at: str | None = None
    completed_at: str | None = None
    result_notes: str | None = None
    downtime_hours: float | None = None


class ServiceOrderCreate(ServiceOrderBase):
    tasks: list[ServiceOrderTaskCreate] = []


class ServiceOrderUpdate(BaseModel):
    status: str | None = None
    scheduled_date: date | None = None
    started_at: str | None = None
    completed_at: str | None = None
    result_notes: str | None = None
    downtime_hours: float | None = None


class ServiceOrderResponse(ServiceOrderBase):
    id: str
    order_number: str
    performed_by: str | None = None
    assisted_by: str | None = None
    created_by: str | None = None
    tasks: list[ServiceOrderTaskResponse] = []
    created_at: str | None = None
    updated_at: str | None = None

    model_config = ConfigDict(from_attributes=True)
