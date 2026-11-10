from schemas.user import AppUserCreate, AppUserUpdate, AppUserResponse
from schemas.ticket import (
    TicketCreate,
    TicketDetailResponse,
    TicketListResponse,
    TicketResponse,
    TicketUpdate,
)
from schemas.conversation import ReportSessionCreate, ReportSessionUpdate, ReportSessionResponse
from schemas.equipment import (
    EquipmentCreate,
    EquipmentListResponse,
    EquipmentResponse,
    EquipmentUpdate,
)
from schemas.service import ServiceCreate, ServiceResponse
from schemas.location import LocationCreate, LocationResponse

# Fase 2: activo biomédico, documentos, mantenimiento y calibraciones
from schemas.staff_profile import (
    StaffProfileCreate,
    StaffProfileUpdate,
    StaffProfileResponse,
)
from schemas.equipment_document import (
    EquipmentDocumentCreate,
    EquipmentDocumentListResponse,
    EquipmentDocumentRequirementCreate,
    EquipmentDocumentRequirementListResponse,
    EquipmentDocumentRequirementResponse,
    EquipmentDocumentRequirementUpdate,
    EquipmentDocumentResponse,
    EquipmentDocumentTypeCreate,
    EquipmentDocumentTypeListResponse,
    EquipmentDocumentTypeResponse,
    EquipmentDocumentTypeUpdate,
    EquipmentDocumentUpdate,
)
from schemas.maintenance_plan import (
    EquipmentMaintenancePlanCreate,
    EquipmentMaintenancePlanListResponse,
    EquipmentMaintenancePlanResponse,
    EquipmentMaintenancePlanUpdate,
    MaintenancePlanTemplateCreate,
    MaintenancePlanTemplateListResponse,
    MaintenancePlanTemplateResponse,
    MaintenancePlanTemplateTaskResponse,
    MaintenancePlanTemplateUpdate,
)
from schemas.service_order import (
    ServiceOrderCreate,
    ServiceOrderFromTicketCreate,
    ServiceOrderListResponse,
    ServiceOrderResponse,
    ServiceOrderTaskCreate,
    ServiceOrderTaskResponse,
    ServiceOrderTaskUpdate,
    ServiceOrderUpdate,
)
from schemas.calibration import (
    CalibrationCreate,
    CalibrationListResponse,
    CalibrationResponse,
    CalibrationUpdate,
)
