from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.equipment import EquipmentResponse


OrderType = Literal["corrective", "preventive", "installation"]

Fault = Literal[
    "misuse", "accessories", "mechanical", "hydraulic", "electronic",
    "connections", "battery", "software", "wear", "none", "other",
]
Measure = Literal[
    "function_test", "safety_test", "repair", "technical_advice",
    "adjustment", "connections", "verification", "removal", "replacement", "other",
]
FinalEquipmentStatus = Literal[
    "working", "waiting_parts", "out_of_service", "removed",
    "recommend_disposal", "out_of_range",
]


class ServiceMaterial(BaseModel):
    code: str | None = Field(default=None, max_length=120)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    value: Decimal = Field(ge=0, max_digits=15, decimal_places=2)


class ServiceReport(BaseModel):
    faults: list[Fault] = Field(default_factory=list)
    fault_other: str | None = Field(default=None, max_length=1000)
    procedure: str | None = Field(default=None, max_length=10000)
    measures: list[Measure] = Field(default_factory=list)
    measure_other: str | None = Field(default=None, max_length=1000)
    materials: list[ServiceMaterial] = Field(default_factory=list)
    observations: str | None = Field(default=None, max_length=5000)
    final_status: FinalEquipmentStatus | None = None

    @model_validator(mode="after")
    def validate_details(self):
        if "none" in self.faults and len(self.faults) > 1:
            raise ValueError("Sin falla no puede combinarse con otras fallas")
        if "other" in self.faults and not (self.fault_other or "").strip():
            raise ValueError("Detalle la otra falla detectada")
        if "other" in self.measures and not (self.measure_other or "").strip():
            raise ValueError("Detalle la otra medida aplicada")
        return self


class ServiceOrderTaskBase(BaseModel):
    description: str
    task_kind: Literal["verification", "measurement"] = "verification"
    unit: str | None = None
    source_reference: str | None = None
    result: Literal["pass", "fail", "not_applicable"] | None = None
    measured_value: str | None = None
    is_completed: bool = False
    completed_at: datetime | None = None
    completed_by: str | None = None
    notes: str | None = None
    order_index: int = 0


class ServiceOrderTaskCreate(ServiceOrderTaskBase):
    pass


class ServiceOrderTaskUpdate(BaseModel):
    is_completed: bool | None = None
    result: Literal["pass", "fail", "not_applicable"] | None = None
    measured_value: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class ServiceOrderTaskResponse(ServiceOrderTaskBase):
    id: str

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderBase(BaseModel):
    equipment_id: str
    order_type: OrderType
    source: str = "ticket"
    ticket_id: str
    equipment_maintenance_plan_id: str | None = None
    status: str = "pending"
    scheduled_date: date | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result_notes: str | None = None
    downtime_hours: float | None = None
    assigned_to: str | None = None
    priority: str | None = None


class ServiceOrderCreate(ServiceOrderBase):
    tasks: list[ServiceOrderTaskCreate] = []


class ServiceOrderUpdate(BaseModel):
    status: str | None = None
    scheduled_date: date | None = None
    started_at: str | None = None
    completed_at: str | None = None
    result_notes: str | None = None
    downtime_hours: float | None = None
    order_type: OrderType | None = None
    priority: str | None = None
    assigned_to: str | None = None


class ServiceOrderFromTicketCreate(BaseModel):
    """Datos para crear una orden de servicio vinculada a un ticket."""

    order_type: OrderType
    equipment_id: str | None = None
    equipment_maintenance_plan_id: str | None = None
    status: str = "pending"
    scheduled_date: date | None = None
    set_equipment_out_of_service: bool = False
    priority: str | None = None
    assigned_to: str | None = None
    tasks: list[ServiceOrderTaskCreate] = []


class ServiceOrderClose(BaseModel):
    """Datos para cerrar/completar una orden de servicio."""

    result_notes: str | None = None
    downtime_hours: float | None = None
    completed_at: datetime | None = None
    close_ticket: bool = True
    set_equipment_operational: bool = False


class ServiceOrderTicketSummary(BaseModel):
    id: str
    photo_url: str | None = None
    ticket_number: str
    description: str
    created_at: datetime
    service_name_at_report: str | None = None
    service: "ServiceOrderTicketServiceSummary | None" = None
    reporter: "ServiceOrderTicketReporterSummary | None" = None

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderTicketServiceSummary(BaseModel):
    name: str

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderTicketReporterSummary(BaseModel):
    full_name: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ServiceOrderResponse(ServiceOrderBase):
    # Las órdenes históricas de otros tipos siguen siendo legibles.
    order_type: str
    preventive_protocol: str | None = None
    service_report: ServiceReport | None = None
    id: str
    order_number: str
    performed_by: str | None = None
    assisted_by: str | None = None
    assigned_to: str | None = None
    created_by: str | None = None
    tasks: list[ServiceOrderTaskResponse] = []
    created_at: datetime
    updated_at: datetime | None = None

    equipment: EquipmentResponse | None = None
    ticket: ServiceOrderTicketSummary | None = None

    model_config = ConfigDict(from_attributes=True)


ServiceOrderTicketSummary.model_rebuild()


class ServiceOrderListResponse(BaseModel):
    items: list[ServiceOrderResponse]
    total: int
    skip: int
    limit: int
