from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from schemas.equipment import EquipmentResponse


class CalibrationBase(BaseModel):
    equipment_id: str
    service_order_id: str | None = None
    equipment_document_id: str | None = None
    calibration_date: date
    next_calibration_date: date | None = None
    performed_by: str | None = None
    is_external: bool = False
    result: str = "pending"  # Valores validos: approved, conditional, rejected, pending
    result_notes: str | None = None
    measurements: dict[str, Any] | None = None


class CalibrationCreate(CalibrationBase):
    pass


class CalibrationUpdate(BaseModel):
    calibration_date: date | None = None
    next_calibration_date: date | None = None
    performed_by: str | None = None
    is_external: bool | None = None
    result: str | None = None
    result_notes: str | None = None
    measurements: dict[str, Any] | None = None


class CalibrationResponse(CalibrationBase):
    id: str
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    equipment: EquipmentResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class CalibrationListResponse(BaseModel):
    items: list[CalibrationResponse]
    total: int
    skip: int
    limit: int
