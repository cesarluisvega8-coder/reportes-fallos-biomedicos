from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict


class CalibrationBase(BaseModel):
    equipment_id: str
    service_order_id: str | None = None
    equipment_document_id: str | None = None
    calibration_date: date
    next_calibration_date: date | None = None
    performed_by: str | None = None
    is_external: bool = False
    result: str = "pending"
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
    created_at: str | None = None
    updated_at: str | None = None

    model_config = ConfigDict(from_attributes=True)
