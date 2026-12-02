from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EquipmentStatusHistoryBase(BaseModel):
    previous_status: str | None = None
    new_status: str
    notes: str | None = None


class EquipmentStatusHistoryCreate(EquipmentStatusHistoryBase):
    service_order_id: str | None = None


class EquipmentStatusHistoryResponse(EquipmentStatusHistoryBase):
    id: str
    equipment_id: str
    changed_at: datetime
    changed_by: str | None = None
    service_order_id: str | None = None
    resolved_at: datetime | None = None
    downtime_duration_hours: float | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentStatusHistoryListResponse(BaseModel):
    items: list[EquipmentStatusHistoryResponse]
    total: int
