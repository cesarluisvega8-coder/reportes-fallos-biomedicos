from schemas.user import AppUserCreate, AppUserUpdate, AppUserResponse
from schemas.ticket import TicketCreate, TicketUpdate, TicketResponse
from schemas.conversation import ReportSessionCreate, ReportSessionUpdate, ReportSessionResponse
from schemas.equipment import EquipmentCreate, EquipmentResponse
from schemas.service import ServiceCreate, ServiceResponse
from schemas.location import LocationCreate, LocationResponse

# Fase 2: activo biomédico, documentos, mantenimiento y calibraciones
from schemas.staff_profile import (
    StaffProfileCreate,
    StaffProfileUpdate,
    StaffProfileResponse,
)
from schemas.equipment_document import (
    EquipmentDocumentTypeCreate,
    EquipmentDocumentTypeUpdate,
    EquipmentDocumentTypeResponse,
    EquipmentDocumentRequirementCreate,
    EquipmentDocumentRequirementUpdate,
    EquipmentDocumentRequirementResponse,
    EquipmentDocumentCreate,
    EquipmentDocumentUpdate,
    EquipmentDocumentResponse,
)
from schemas.maintenance_plan import (
    MaintenancePlanTemplateCreate,
    MaintenancePlanTemplateUpdate,
    MaintenancePlanTemplateResponse,
    MaintenancePlanTemplateTaskResponse,
    EquipmentMaintenancePlanCreate,
    EquipmentMaintenancePlanUpdate,
    EquipmentMaintenancePlanResponse,
)
from schemas.service_order import (
    ServiceOrderCreate,
    ServiceOrderUpdate,
    ServiceOrderResponse,
    ServiceOrderTaskCreate,
    ServiceOrderTaskUpdate,
    ServiceOrderTaskResponse,
)
from schemas.calibration import (
    CalibrationCreate,
    CalibrationUpdate,
    CalibrationResponse,
)
