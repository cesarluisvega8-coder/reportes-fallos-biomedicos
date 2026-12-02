from models.user import AppUser
from models.equipment import Equipment
from models.equipment_type import EquipmentType
from models.headquarter import Headquarter
from models.service import Service
from models.location import Location
from models.equipment_assignment import EquipmentAssignment
from models.report_session import ReportSession
from models.whatsapp_inbound_message import WhatsAppInboundMessage
from models.ticket import Ticket
from models.ticket_attachment import TicketAttachment

# Fase 2: activo biomédico, documentos, mantenimiento y calibraciones
from models.staff_profile import StaffProfile
from models.equipment_document_type import EquipmentDocumentType
from models.equipment_document_requirement import EquipmentDocumentRequirement
from models.equipment_document import EquipmentDocument
from models.maintenance_plan_template import MaintenancePlanTemplate
from models.maintenance_plan_template_task import MaintenancePlanTemplateTask
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.service_order import ServiceOrder
from models.service_order_task import ServiceOrderTask
from models.service_order_phase import ServiceOrderPhase
from models.calibration import Calibration

# Fase 5: histórico de cambios de estado operativo
from models.equipment_status_history import EquipmentStatusHistory
