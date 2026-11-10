from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from schemas.equipment import EquipmentResponse


class MaintenancePlanTemplateTaskBase(BaseModel):
    description: str
    estimated_duration_minutes: int | None = None
    order_index: int = 0


class MaintenancePlanTemplateTaskCreate(MaintenancePlanTemplateTaskBase):
    pass


class MaintenancePlanTemplateTaskResponse(MaintenancePlanTemplateTaskBase):
    id: str
    plan_template_id: str

    model_config = ConfigDict(from_attributes=True)


class MaintenancePlanTemplateBase(BaseModel):
    name: str
    description: str | None = None
    default_frequency_months: int | None = None
    is_active: bool = True


class MaintenancePlanTemplateCreate(MaintenancePlanTemplateBase):
    tasks: list[MaintenancePlanTemplateTaskCreate] = []


class MaintenancePlanTemplateUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    default_frequency_months: int | None = None
    is_active: bool | None = None


class MaintenancePlanTemplateResponse(MaintenancePlanTemplateBase):
    id: str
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
