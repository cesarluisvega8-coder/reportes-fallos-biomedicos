from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EquipmentCreate(BaseModel):
    name: str
    equipment_type_id: str
    headquarter_id: str
    service_id: str
    maintenance_plan_template_id: str | None = None
    location_id: str | None = None
    location_name: str | None = None
    criticality: str
    operational_status: str
    ownership: str

    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    inventory_number: str | None = None

    maintenance_frequency_months: Literal[6] = 6
    invima_registration: str | None = None
    invima_risk_class: str | None = None
    requires_calibration: bool = False
    preventive_performer: str | None = None
    preventive_performer_name: str | None = None
    contract_reference: str | None = None

    acquisition_date: date | None = None
    warranty_end_date: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def require_location(self):
        if not (self.location_name and self.location_name.strip()) and not self.location_id:
            raise ValueError("Ingrese una ubicación")
        if self.location_name:
            self.location_name = self.location_name.strip()
        return self


class EquipmentUpdate(BaseModel):
    name: str | None = None
    equipment_type_id: str | None = None
    headquarter_id: str | None = None
    service_id: str | None = None
    location_id: str | None = None
    location_name: str | None = None
    criticality: str | None = None
    operational_status: str | None = None
    ownership: str | None = None

    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    inventory_number: str | None = None

    maintenance_frequency_months: Literal[6] | None = None
    invima_registration: str | None = None
    invima_risk_class: str | None = None
    requires_calibration: bool | None = None
    preventive_performer: str | None = None
    preventive_performer_name: str | None = None
    contract_reference: str | None = None

    acquisition_date: date | None = None
    warranty_end_date: date | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_semiannual_frequency(self):
        if "maintenance_frequency_months" in self.model_fields_set and self.maintenance_frequency_months is None:
            raise ValueError("La frecuencia preventiva debe ser de 6 meses")
        return self


class EquipmentResponse(BaseModel):
    id: str
    internal_code: str
    public_identifier: str
    name: str
    equipment_type_id: str
    equipment_type_name: str

    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    inventory_number: str | None = None

    headquarter_id: str
    service_id: str
    location_id: str | None = None
    location_name: str | None = None

    criticality: str
    operational_status: str
    administrative_status: str | None = None

    maintenance_frequency_months: int | None = None
    invima_registration: str | None = None
    invima_risk_class: str | None = None
    requires_calibration: bool
    preventive_performer: str | None = None
    preventive_performer_name: str | None = None
    ownership: str
    contract_reference: str | None = None

    acquisition_date: date | None = None
    warranty_end_date: date | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentWithRelationsResponse(EquipmentResponse):
    equipment_type: "EquipmentTypeResponse | None" = None
    headquarter: "HeadquarterResponse | None" = None
    service: "ServiceWithHeadquarterResponse | None" = None
    location: "LocationWithHeadquarterResponse | None" = None

    model_config = ConfigDict(from_attributes=True)


class EquipmentPreventiveSummary(BaseModel):
    protocol: str | None = None
    plan_name: str | None = None
    plan_template_id: str | None = None
    last_maintenance_date: date | None = None
    next_due_date: date | None = None


from schemas.equipment_type import EquipmentTypeResponse
from schemas.headquarter import HeadquarterResponse
from schemas.service import ServiceWithHeadquarterResponse
from schemas.location import LocationWithHeadquarterResponse

EquipmentWithRelationsResponse.model_rebuild()


class EquipmentListResponse(BaseModel):
    items: list[EquipmentWithRelationsResponse]
    total: int
    skip: int
    limit: int


class EquipmentGroupByService(BaseModel):
    headquarter_id: str
    headquarter_name: str
    service_id: str
    service_name: str
    equipment_count: int
    equipment: list[EquipmentResponse]


class EquipmentGroupByType(BaseModel):
    headquarter_id: str
    headquarter_name: str
    equipment_type_id: str
    equipment_type_name: str
    equipment_count: int
    equipment: list[EquipmentResponse]


class EquipmentInventoryByServiceResponse(BaseModel):
    groups: list[EquipmentGroupByService]


class EquipmentInventoryByTypeResponse(BaseModel):
    groups: list[EquipmentGroupByType]


class EquipmentCategoryByService(BaseModel):
    headquarter_id: str
    headquarter_name: str
    service_id: str
    service_name: str
    equipment_count: int
    out_of_service_count: int
    high_criticality_count: int


class EquipmentCategoryByType(BaseModel):
    headquarter_id: str
    headquarter_name: str
    equipment_type_id: str
    equipment_type_name: str
    equipment_count: int
    out_of_service_count: int
    high_criticality_count: int


class EquipmentHeadquarterCategory(BaseModel):
    headquarter_id: str
    headquarter_name: str
    service_count: int
    equipment_count: int
    out_of_service_count: int
    high_criticality_count: int


class EquipmentServiceCategoriesResponse(BaseModel):
    groups: list[EquipmentCategoryByService]


class EquipmentTypeCategoriesResponse(BaseModel):
    groups: list[EquipmentCategoryByType]


class EquipmentHeadquarterCategoriesResponse(BaseModel):
    groups: list[EquipmentHeadquarterCategory]


class EquipmentOptionsResponse(BaseModel):
    criticality: list[str]
    operational_status: list[str]
    ownership: list[str]
    preventive_performer: list[str]
