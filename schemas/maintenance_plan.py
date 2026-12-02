from datetime import date, datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.equipment import EquipmentResponse


class MaintenancePlanTemplateTaskBase(BaseModel):
    description: str = Field(min_length=2, max_length=2000)
    task_kind: Literal["verification", "measurement"] = "verification"
    unit: str | None = Field(default=None, max_length=60)
    source_reference: str | None = Field(default=None, max_length=240)
    estimated_duration_minutes: int | None = None
    order_index: int = 0

    @model_validator(mode="after")
    def require_measurement_unit(self):
        if self.task_kind == "measurement" and not (self.unit or "").strip():
            raise ValueError("Indique la unidad de la medición")
        if self.task_kind == "verification" and self.unit:
            raise ValueError("Una verificación no lleva unidad")
        return self


class MaintenancePlanTemplateTaskCreate(MaintenancePlanTemplateTaskBase):
    pass


class MaintenancePlanTemplateTaskResponse(MaintenancePlanTemplateTaskBase):
    id: str
    plan_template_id: str

    model_config = ConfigDict(from_attributes=True)


class MaintenancePlanTemplateBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    equipment_type_id: str
    service_id: str | None = None
    description: str | None = None
    default_frequency_months: Literal[6] = 6
    is_active: bool = True


class MaintenancePlanTemplateCreate(MaintenancePlanTemplateBase):
    service_id: str
    tasks: list[MaintenancePlanTemplateTaskCreate] = Field(min_length=1)


class PreventiveEquipmentTypeLinkRequest(BaseModel):
    source_plan_id: str | None = Field(default=None, min_length=1)


class MaintenancePlanTemplateUpdate(BaseModel):
    name: str | None = None
    service_id: str | None = None
    description: str | None = None
    default_frequency_months: Literal[6] | None = None
    is_active: bool | None = None
    tasks: list[MaintenancePlanTemplateTaskCreate] | None = Field(default=None, min_length=1)


class MaintenancePlanTemplateResponse(MaintenancePlanTemplateBase):
    id: str
    # Plantillas históricas sin tipo asignado siguen siendo legibles.
    equipment_type_id: str | None = None
    default_frequency_months: int | None = None
    tasks: list[MaintenancePlanTemplateTaskResponse] = []
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class MaintenancePlanTemplateListResponse(BaseModel):
    items: list[MaintenancePlanTemplateResponse]
    total: int
    skip: int
    limit: int


class EquipmentMaintenancePlanBase(BaseModel):
    equipment_id: str
    plan_template_id: str
    start_date: date
    next_due_date: date | None = None
    custom_frequency_months: int | None = None
    notes: str | None = None
    is_active: bool = True


class EquipmentMaintenancePlanCreate(EquipmentMaintenancePlanBase):
    pass


class EquipmentMaintenancePlanUpdate(BaseModel):
    start_date: date | None = None
    next_due_date: date | None = None
    custom_frequency_months: int | None = None
    notes: str | None = None
    is_active: bool | None = None


class EquipmentMaintenancePlanResponse(EquipmentMaintenancePlanBase):
    id: str
    created_at: datetime
    updated_at: datetime | None = None

    equipment: EquipmentResponse | None = None
    plan_template: MaintenancePlanTemplateResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentMaintenancePlanListResponse(BaseModel):
    items: list[EquipmentMaintenancePlanResponse]
    total: int
    skip: int
    limit: int
