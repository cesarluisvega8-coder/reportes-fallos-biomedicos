import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from models.calibration import Calibration
from models.equipment import Equipment
from models.equipment_document import EquipmentDocument
from models.equipment_document_requirement import EquipmentDocumentRequirement
from models.equipment_document_type import EquipmentDocumentType
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.maintenance_plan_template import MaintenancePlanTemplate
from models.service_order import ServiceOrder
from models.service_order_phase import ServiceOrderPhase
from models.service_order_task import ServiceOrderTask
from models.ticket import Ticket
from schemas.calibration import CalibrationCreate, CalibrationUpdate
from schemas.equipment_document import (
    EquipmentDocumentCreate,
    EquipmentDocumentRequirementCreate,
    EquipmentDocumentRequirementUpdate,
    EquipmentDocumentTypeCreate,
    EquipmentDocumentTypeUpdate,
    EquipmentDocumentUpdate,
)
from schemas.maintenance_plan import (
    EquipmentMaintenancePlanCreate,
    EquipmentMaintenancePlanUpdate,
)
from schemas.service_order import (
    ServiceReport,
    ServiceOrderClose,
    ServiceOrderCreate,
    ServiceOrderFromTicketCreate,
    ServiceOrderTaskCreate,
    ServiceOrderTaskUpdate,
    ServiceOrderUpdate,
)
from services.equipment_status_history_service import (
    record_equipment_status_change,
)
from services.preventive_plan_service import (
    apply_task_result, plan_for_preventive_order, snapshot_tasks, next_due,
)
from services.storage_service import delete_equipment_document_object, upload_equipment_document


# ============================================================
# Equipment document types
# ============================================================


async def create_document_type(
    db: AsyncSession, data: EquipmentDocumentTypeCreate
) -> EquipmentDocumentType:
    document_type = EquipmentDocumentType(id=str(uuid.uuid4()), **data.model_dump())
    db.add(document_type)
    await db.commit()
    await db.refresh(document_type)
    return document_type


async def get_document_type(
    db: AsyncSession, document_type_id: str
) -> EquipmentDocumentType | None:
    result = await db.execute(
        select(EquipmentDocumentType).where(EquipmentDocumentType.id == document_type_id)
    )
    return result.scalar_one_or_none()


async def get_document_types(
    db: AsyncSession, skip: int = 0, limit: int = 100, is_active: bool | None = None
):
    query = select(EquipmentDocumentType)
    if is_active is not None:
        query = query.where(EquipmentDocumentType.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(EquipmentDocumentType.name).offset(skip).limit(limit)
    )
    return result.scalars().all(), total


async def update_document_type(
    db: AsyncSession, document_type_id: str, data: EquipmentDocumentTypeUpdate
) -> EquipmentDocumentType | None:
    document_type = await get_document_type(db, document_type_id)
    if not document_type:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(document_type, field, value)

    await db.commit()
    await db.refresh(document_type)
    return document_type


# ============================================================
# Equipment document requirements
# ============================================================


async def create_document_requirement(
    db: AsyncSession, data: EquipmentDocumentRequirementCreate
) -> EquipmentDocumentRequirement:
    requirement = EquipmentDocumentRequirement(
        id=str(uuid.uuid4()), **data.model_dump()
    )
    db.add(requirement)
    await db.commit()

    result = await db.execute(
        select(EquipmentDocumentRequirement)
        .options(
            joinedload(EquipmentDocumentRequirement.equipment),
            joinedload(EquipmentDocumentRequirement.document_type),
        )
        .where(EquipmentDocumentRequirement.id == requirement.id)
    )
    return result.scalar_one()


async def get_document_requirement(
    db: AsyncSession, requirement_id: str
) -> EquipmentDocumentRequirement | None:
    result = await db.execute(
        select(EquipmentDocumentRequirement)
        .options(
            joinedload(EquipmentDocumentRequirement.equipment),
            joinedload(EquipmentDocumentRequirement.document_type),
        )
        .where(EquipmentDocumentRequirement.id == requirement_id)
    )
    return result.scalar_one_or_none()


async def get_document_requirements_by_equipment(
    db: AsyncSession, equipment_id: str
) -> list[EquipmentDocumentRequirement]:
    result = await db.execute(
        select(EquipmentDocumentRequirement)
        .options(
            joinedload(EquipmentDocumentRequirement.equipment),
            joinedload(EquipmentDocumentRequirement.document_type),
        )
        .where(EquipmentDocumentRequirement.equipment_id == equipment_id)
        .order_by(EquipmentDocumentRequirement.created_at.desc())
    )
    return result.scalars().all()


async def update_document_requirement(
    db: AsyncSession, requirement_id: str, data: EquipmentDocumentRequirementUpdate
) -> EquipmentDocumentRequirement | None:
    result = await db.execute(
        select(EquipmentDocumentRequirement).where(
            EquipmentDocumentRequirement.id == requirement_id
        )
    )
    requirement = result.scalar_one_or_none()
    if not requirement:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(requirement, field, value)

    await db.commit()

    result = await db.execute(
        select(EquipmentDocumentRequirement)
        .options(
            joinedload(EquipmentDocumentRequirement.equipment),
            joinedload(EquipmentDocumentRequirement.document_type),
        )
        .where(EquipmentDocumentRequirement.id == requirement_id)
    )
    return result.scalar_one()


async def delete_document_requirement(
    db: AsyncSession, requirement_id: str
) -> bool:
    result = await db.execute(
        select(EquipmentDocumentRequirement).where(
            EquipmentDocumentRequirement.id == requirement_id
        )
    )
    requirement = result.scalar_one_or_none()
    if not requirement:
        return False

    await db.delete(requirement)
    await db.commit()
    return True


# ============================================================
# Equipment documents
# ============================================================


async def create_equipment_document(
    db: AsyncSession, data: EquipmentDocumentCreate
) -> EquipmentDocument:
    document = EquipmentDocument(id=str(uuid.uuid4()), **data.model_dump())
    db.add(document)
    await db.commit()

    result = await db.execute(
        select(EquipmentDocument)
        .options(
            joinedload(EquipmentDocument.equipment),
            joinedload(EquipmentDocument.document_type),
        )
        .where(EquipmentDocument.id == document.id)
    )
    return result.scalar_one()


async def get_equipment_document(
    db: AsyncSession, document_id: str
) -> EquipmentDocument | None:
    result = await db.execute(
        select(EquipmentDocument)
        .options(
            joinedload(EquipmentDocument.equipment),
            joinedload(EquipmentDocument.document_type),
        )
        .where(EquipmentDocument.id == document_id)
    )
    return result.scalar_one_or_none()


async def create_service_order_document(
    db: AsyncSession,
    order_id: str,
    upload_id: uuid.UUID,
    file_name: str,
    content: bytes,
    uploaded_by: str | None,
) -> EquipmentDocument:
    order = await db.scalar(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update(of=ServiceOrder)
    )
    if not order:
        raise LookupError("Orden de servicio no encontrada")
    return await _store_equipment_document(
        db, str(upload_id), order.equipment_id, order.id, file_name, content, uploaded_by,
        allow_create=order.status in ("pending", "in_progress"),
    )


async def create_direct_equipment_document(
    db: AsyncSession,
    equipment_id: str,
    upload_id: uuid.UUID,
    file_name: str,
    content: bytes,
    uploaded_by: str | None,
) -> EquipmentDocument:
    existing_id = await db.scalar(
        select(Equipment.id).where(Equipment.id == equipment_id).with_for_update(of=Equipment)
    )
    if not existing_id:
        raise LookupError("Equipo no encontrado")
    return await _store_equipment_document(
        db, str(upload_id), equipment_id, None, file_name, content, uploaded_by,
    )


async def _store_equipment_document(
    db: AsyncSession, document_id: str, equipment_id: str, service_order_id: str | None,
    file_name: str, content: bytes, uploaded_by: str | None, *, allow_create: bool = True,
) -> EquipmentDocument:
    object_key = EquipmentDocument.storage_key_for(document_id, service_order_id)
    existing = await get_equipment_document(db, document_id)
    if existing:
        if (existing.equipment_id != equipment_id or existing.service_order_id != service_order_id
                or existing.storage_path != object_key):
            raise ValueError("El identificador de carga ya pertenece a otro documento")
        return existing
    if not allow_create:
        raise ValueError("Solo se pueden adjuntar archivos a una orden pendiente o en atención")
    type_name = "Adjunto de orden de servicio" if service_order_id else "Documento del equipo"
    await db.execute(
        insert(EquipmentDocumentType).values(id=str(uuid.uuid4()), name=type_name)
        .on_conflict_do_nothing(index_elements=[EquipmentDocumentType.name])
    )
    type_id = await db.scalar(select(EquipmentDocumentType.id).where(EquipmentDocumentType.name == type_name))
    document = EquipmentDocument(
        id=document_id, equipment_id=equipment_id, service_order_id=service_order_id,
        document_type_id=type_id, title=file_name, file_name=file_name,
        storage_path=object_key, mime_type="application/octet-stream", uploaded_by=uploaded_by,
    )
    db.add(document)
    await db.flush()
    await upload_equipment_document(object_key, content)
    await db.commit()
    return await get_equipment_document(db, document_id)


async def get_equipment_documents(
    db: AsyncSession,
    equipment_id: str | None = None,
    document_type_id: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(EquipmentDocument).outerjoin(
        ServiceOrder, EquipmentDocument.service_order_id == ServiceOrder.id
    ).where(or_(
        EquipmentDocument.service_order_id.is_(None),
        ServiceOrder.status == "completed",
    ))
    if equipment_id:
        query = query.where(EquipmentDocument.equipment_id == equipment_id)
    if document_type_id:
        query = query.where(EquipmentDocument.document_type_id == document_type_id)

    total = await db.scalar(select(func.count()).select_from(query.subquery()))

    result = await db.execute(
        query.order_by(EquipmentDocument.created_at.desc())
        .options(
            joinedload(EquipmentDocument.equipment),
            joinedload(EquipmentDocument.document_type),
        )
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all(), total


async def update_equipment_document(
    db: AsyncSession, document_id: str, data: EquipmentDocumentUpdate
) -> EquipmentDocument | None:
    result = await db.execute(
        select(EquipmentDocument).where(EquipmentDocument.id == document_id)
    )
    document = result.scalar_one_or_none()
    if not document:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(document, field, value)

    await db.commit()

    result = await db.execute(
        select(EquipmentDocument)
        .options(
            joinedload(EquipmentDocument.equipment),
            joinedload(EquipmentDocument.document_type),
        )
        .where(EquipmentDocument.id == document_id)
    )
    return result.scalar_one()


async def delete_equipment_document(
    db: AsyncSession, document_id: str, equipment_id: str | None = None
) -> bool:
    query = select(EquipmentDocument).where(EquipmentDocument.id == document_id)
    if equipment_id is not None:
        query = query.where(
            EquipmentDocument.equipment_id == equipment_id,
            EquipmentDocument.service_order_id.is_(None),
        )
    document = await db.scalar(query.with_for_update(of=EquipmentDocument))
    if not document:
        return False

    await db.delete(document)
    await db.flush()
    if document.has_managed_file:
        await delete_equipment_document_object(document.storage_path)
    await db.commit()
    return True


# ============================================================
# Equipment maintenance plans
# ============================================================


async def create_equipment_maintenance_plan(
    db: AsyncSession, data: EquipmentMaintenancePlanCreate
) -> EquipmentMaintenancePlan:
    plan = EquipmentMaintenancePlan(id=str(uuid.uuid4()), **data.model_dump())
    db.add(plan)
    await db.commit()

    result = await db.execute(
        select(EquipmentMaintenancePlan)
        .options(
            joinedload(EquipmentMaintenancePlan.equipment),
            joinedload(EquipmentMaintenancePlan.plan_template),
        )
        .where(EquipmentMaintenancePlan.id == plan.id)
    )
    return result.scalar_one()


async def get_equipment_maintenance_plan(
    db: AsyncSession, plan_id: str
) -> EquipmentMaintenancePlan | None:
    result = await db.execute(
        select(EquipmentMaintenancePlan)
        .options(
            joinedload(EquipmentMaintenancePlan.equipment),
            joinedload(EquipmentMaintenancePlan.plan_template),
        )
        .where(EquipmentMaintenancePlan.id == plan_id)
    )
    return result.scalar_one_or_none()


async def get_equipment_maintenance_plans(
    db: AsyncSession,
    equipment_id: str | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(EquipmentMaintenancePlan)
    if equipment_id:
        query = query.where(EquipmentMaintenancePlan.equipment_id == equipment_id)
    if is_active is not None:
        query = query.where(EquipmentMaintenancePlan.is_active == is_active)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(EquipmentMaintenancePlan.start_date.desc())
        .options(
            joinedload(EquipmentMaintenancePlan.equipment),
            joinedload(EquipmentMaintenancePlan.plan_template),
        )
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all(), total


async def update_equipment_maintenance_plan(
    db: AsyncSession, plan_id: str, data: EquipmentMaintenancePlanUpdate
) -> EquipmentMaintenancePlan | None:
    result = await db.execute(
        select(EquipmentMaintenancePlan).where(EquipmentMaintenancePlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)

    await db.commit()

    result = await db.execute(
        select(EquipmentMaintenancePlan)
        .options(
            joinedload(EquipmentMaintenancePlan.equipment),
            joinedload(EquipmentMaintenancePlan.plan_template),
        )
        .where(EquipmentMaintenancePlan.id == plan_id)
    )
    return result.scalar_one()


async def delete_equipment_maintenance_plan(
    db: AsyncSession, plan_id: str
) -> bool:
    result = await db.execute(
        select(EquipmentMaintenancePlan).where(EquipmentMaintenancePlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        return False

    await db.delete(plan)
    await db.commit()
    return True


# ============================================================
# Service orders
# ============================================================


async def _generate_order_number(db: AsyncSession) -> str:
    """Genera un numero legible de orden: OS-AAAA-NNNNNN."""
    year = datetime.now(timezone.utc).year
    prefix = f"OS-{year}-"

    result = await db.execute(
        select(ServiceOrder.order_number)
        .where(ServiceOrder.order_number.like(f"{prefix}%"))
        .order_by(ServiceOrder.order_number.desc())
        .limit(1)
    )
    last = result.scalar_one_or_none()

    if last:
        try:
            last_number = int(last.split("-")[-1])
        except ValueError:
            last_number = 0
    else:
        last_number = 0

    return f"{prefix}{last_number + 1:06d}"


async def create_service_order(
    db: AsyncSession, data: ServiceOrderCreate, created_by: str | None = None
) -> ServiceOrder:
    order_number = await _generate_order_number(db)
    tasks_data = data.tasks or []
    order_data = data.model_dump(exclude={"tasks"})
    template = None
    if data.order_type == "preventive":
        if tasks_data:
            raise ValueError("Las tareas preventivas se copian de la plantilla, no se envían manualmente")
        plan, template = await plan_for_preventive_order(db, data.equipment_id)
        if data.equipment_maintenance_plan_id and data.equipment_maintenance_plan_id != plan.id:
            raise ValueError("El plan no corresponde al equipo")
        order_data["equipment_maintenance_plan_id"] = plan.id
        from services.preventive_protocol_catalog import protocol_for_equipment_type
        from models.service import Service
        from models.equipment import Equipment
        equipment = await db.get(Equipment, data.equipment_id)
        service = await db.get(Service, equipment.service_id) if equipment.service_id else None
        order_data["preventive_protocol"] = (
            protocol_for_equipment_type(equipment.equipment_type_name, service.name) if service else None
        )
    elif data.equipment_maintenance_plan_id:
        raise ValueError("Solo una orden preventiva puede asociarse a un plan")

    order = ServiceOrder(
        id=str(uuid.uuid4()),
        order_number=order_number,
        created_by=created_by,
        **order_data,
    )
    db.add(order)
    await db.flush()

    for task_data in tasks_data:
        task = ServiceOrderTask(
            id=str(uuid.uuid4()),
            service_order_id=order.id,
            **task_data.model_dump(),
        )
        db.add(task)
    if template:
        db.add_all(snapshot_tasks(order.id, template.tasks))

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order.id)
    )
    return result.scalar_one()


async def get_service_order(db: AsyncSession, order_id: str) -> ServiceOrder | None:
    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order_id)
    )
    return result.scalar_one_or_none()


async def get_service_orders(
    db: AsyncSession,
    equipment_id: str | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(ServiceOrder)
    if equipment_id:
        query = query.where(ServiceOrder.equipment_id == equipment_id)
    if status:
        query = query.where(ServiceOrder.status.ilike(status.strip()))

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(ServiceOrder.created_at.desc())
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all(), total


async def get_service_orders_by_ticket(
    db: AsyncSession, ticket_id: str
) -> list[ServiceOrder]:
    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.ticket_id == ticket_id)
        .order_by(ServiceOrder.created_at.desc())
    )
    return result.scalars().all()


def advance_phase(
    order: ServiceOrder,
    current: ServiceOrderPhase | None,
    name: str,
    at: datetime,
    changed_by: str | None,
    notes: str | None = None,
    expected_current_phase_id: str | None = None,
) -> ServiceOrderPhase:
    if order.status != "in_progress":
        raise ValueError("La orden debe estar en atención para registrar fases")
    if expected_current_phase_id is not None and (
        not current or current.id != expected_current_phase_id or current.ended_at is not None
    ):
        raise ValueError("La fase activa cambió; vuelva a abrir la orden antes de continuar")
    if current and current.ended_at is None:
        current.ended_at = at
    return ServiceOrderPhase(
        id=str(uuid.uuid4()),
        service_order_id=order.id,
        name=name,
        notes=notes,
        started_at=at,
        changed_by=changed_by,
    )


def end_active_phase(phase: ServiceOrderPhase | None, at: datetime) -> None:
    if phase and phase.ended_at is None:
        phase.ended_at = at


def correct_phase(
    order: ServiceOrder, phase: ServiceOrderPhase, name: str, notes: str | None
) -> None:
    if order.status != "in_progress":
        raise ValueError("Solo se pueden corregir fases mientras la orden está en atención")
    phase.name = name.strip()
    phase.notes = notes


async def finish_order_phase(
    db: AsyncSession, order_id: str, phase_id: str
) -> ServiceOrderPhase:
    order = await db.scalar(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update()
    )
    if not order:
        raise ValueError("Orden de servicio no encontrada")
    if order.status != "in_progress":
        raise ValueError("La orden debe estar en atención para terminar una fase")
    phase = await db.scalar(
        select(ServiceOrderPhase).where(
            ServiceOrderPhase.id == phase_id,
            ServiceOrderPhase.service_order_id == order_id,
            ServiceOrderPhase.ended_at.is_(None),
        )
    )
    if not phase:
        raise ValueError("Fase activa no encontrada")
    end_active_phase(phase, datetime.now(timezone.utc))
    await db.commit()
    return phase


async def update_order_phase(
    db: AsyncSession, order_id: str, phase_id: str, name: str, notes: str | None
) -> ServiceOrderPhase:
    order = await db.scalar(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update()
    )
    if not order:
        raise ValueError("Orden de servicio no encontrada")
    phase = await db.scalar(
        select(ServiceOrderPhase).where(
            ServiceOrderPhase.id == phase_id, ServiceOrderPhase.service_order_id == order_id
        )
    )
    if not phase:
        raise ValueError("Fase no encontrada")
    correct_phase(order, phase, name, notes)
    await db.commit()
    return phase


def validate_service_report_edit(order: ServiceOrder) -> None:
    if order.status != "in_progress" or order.order_type not in ("corrective", "installation"):
        raise ValueError("El registro de servicio solo se edita en órdenes correctivas o de instalación en curso")


def ensure_order_mutable(order: ServiceOrder) -> None:
    if order.status in ("completed", "cancelled"):
        raise ValueError("La orden cerrada o cancelada es de solo lectura")


def ensure_order_can_start(order: ServiceOrder) -> None:
    if order.status != "pending":
        raise ValueError("Solo puede iniciarse una orden pendiente")


def validate_service_report_close(order: ServiceOrder) -> None:
    if order.order_type not in ("corrective", "installation"):
        return
    report = order.service_report or {}
    if not (report.get("procedure") or "").strip() or not report.get("final_status"):
        raise ValueError("Complete procedimiento realizado y estado final antes de cerrar la orden")


async def save_service_report(
    db: AsyncSession, order_id: str, data: ServiceReport
) -> ServiceOrder:
    order = await db.scalar(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update()
    )
    if not order:
        raise ValueError("Orden de servicio no encontrada")
    validate_service_report_edit(order)
    order.service_report = data.model_dump(mode="json")
    await db.commit()
    return await get_service_order(db, order_id)


async def list_order_phases(db: AsyncSession, order_id: str) -> list[ServiceOrderPhase]:
    result = await db.execute(
        select(ServiceOrderPhase)
        .where(ServiceOrderPhase.service_order_id == order_id)
        .order_by(ServiceOrderPhase.started_at, ServiceOrderPhase.id)
    )
    return list(result.scalars().all())


async def start_order_phase(
    db: AsyncSession,
    order_id: str,
    name: str,
    notes: str | None,
    changed_by: str | None,
    expected_current_phase_id: str | None = None,
) -> ServiceOrderPhase:
    # El bloqueo de la OS serializa cambios de fase y cierre simultáneos.
    result = await db.execute(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update()
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ValueError("Orden de servicio no encontrada")
    active = await db.scalar(
        select(ServiceOrderPhase).where(
            ServiceOrderPhase.service_order_id == order_id,
            ServiceOrderPhase.ended_at.is_(None),
        )
    )
    phase = advance_phase(
        order, active, name.strip(), datetime.now(timezone.utc), changed_by, notes,
        expected_current_phase_id=expected_current_phase_id,
    )
    if active:
        await db.flush()  # liberar el índice único de fase activa antes del INSERT
    db.add(phase)
    await db.commit()
    return phase


async def create_service_order_from_ticket(
    db: AsyncSession,
    ticket_id: str,
    data: "ServiceOrderFromTicketCreate",
    ticket_equipment_id: str | None = None,
    created_by: str | None = None,
) -> ServiceOrder:
    """Crea una orden de servicio vinculada a un ticket.

    Si no se provee equipment_id, hereda el del ticket cuando existe.
    Si set_equipment_out_of_service es True, marca el equipo como fuera de servicio.
    """
    from schemas.service_order import ServiceOrderCreate

    equipment_id = data.equipment_id or ticket_equipment_id
    if not equipment_id:
        raise ValueError("La orden de servicio requiere un equipment_id")

    order_data = ServiceOrderCreate(
        equipment_id=equipment_id,
        order_type=data.order_type,
        source="ticket",
        ticket_id=ticket_id,
        equipment_maintenance_plan_id=data.equipment_maintenance_plan_id,
        status=data.status,
        scheduled_date=data.scheduled_date,
        priority=data.priority,
        assigned_to=data.assigned_to,
        tasks=data.tasks,
    )
    order = await create_service_order(db, order_data, created_by=created_by)

    if data.set_equipment_out_of_service:
        await record_equipment_status_change(
            db,
            equipment_id=equipment_id,
            new_status="fuera_de_servicio",
            changed_by=created_by,
            service_order_id=order.id,
            notes="Equipo marcado fuera de servicio al crear la orden desde ticket",
        )

    return order


async def close_service_order(
    db: AsyncSession,
    order_id: str,
    data: "ServiceOrderClose",
    closed_by: str | None = None,
) -> ServiceOrder:
    """Cierra una orden de servicio y, opcionalmente, el ticket vinculado.

    Calcula el tiempo de respuesta del ticket si se cierra junto con la orden.
    Opcionalmente vuelve el equipo a operativo.
    """
    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.equipment),
        )
        .where(ServiceOrder.id == order_id)
        .with_for_update(of=ServiceOrder)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ValueError("Orden de servicio no encontrada")

    if order.status != "in_progress":
        raise ValueError("Solo puede cerrarse una orden en atención")

    validate_service_report_close(order)
    if order.order_type == "preventive":
        tasks = (await db.scalars(select(ServiceOrderTask).where(
            ServiceOrderTask.service_order_id == order.id
        ))).all()
        if not tasks or not all(task.is_completed for task in tasks):
            raise ValueError("Complete todas las tareas del formulario preventivo antes de cerrar")
    if data.set_equipment_operational and order.order_type in ("corrective", "installation"):
        if order.service_report["final_status"] != "working":
            raise ValueError("El estado final debe ser 'funcionando correctamente' para volver el equipo a operativo")

    completed_at = data.completed_at or datetime.now(timezone.utc)

    active_phase = await db.scalar(
        select(ServiceOrderPhase).where(
            ServiceOrderPhase.service_order_id == order_id,
            ServiceOrderPhase.ended_at.is_(None),
        )
    )
    if active_phase and completed_at < active_phase.started_at:
        raise ValueError("El cierre no puede ser anterior al inicio de la fase activa")
    end_active_phase(active_phase, completed_at)

    order.status = "completed"
    order.completed_at = completed_at
    if data.result_notes is not None:
        order.result_notes = data.result_notes
    if data.downtime_hours is not None:
        order.downtime_hours = data.downtime_hours

    if data.close_ticket and order.ticket_id and order.ticket:
        ticket = order.ticket
        ticket.status = "CERRADO"
        ticket.closed_at = completed_at
        if ticket.created_at:
            delta = ticket.closed_at - ticket.created_at
            ticket.response_time_hours = round(delta.total_seconds() / 3600, 2)

    if data.set_equipment_operational and order.equipment_id:
        await record_equipment_status_change(
            db,
            equipment_id=order.equipment_id,
            new_status="operativo",
            changed_by=closed_by,
            service_order_id=order.id,
            notes="Equipo vuelto a operativo al cerrar la orden",
        )

    if order.order_type == "preventive" and order.equipment_maintenance_plan_id:
        plan = await db.get(EquipmentMaintenancePlan, order.equipment_maintenance_plan_id)
        if plan and plan.is_active:
            plan.next_due_date = next_due(completed_at.date())

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order_id)
    )
    return result.scalar_one()


async def start_service_order(
    db: AsyncSession,
    order_id: str,
    started_by: str | None = None,
) -> ServiceOrder:
    """Inicia la atención de una orden de servicio."""
    result = await db.execute(
        select(ServiceOrder).where(ServiceOrder.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ValueError("Orden de servicio no encontrada")

    ensure_order_can_start(order)

    order.status = "in_progress"
    order.started_at = datetime.now(timezone.utc)
    order.performed_by = started_by or order.performed_by

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order_id)
    )
    return result.scalar_one()


async def get_equipment_documents_by_service_order(
    db: AsyncSession, order_id: str
) -> list[EquipmentDocument]:
    """Devuelve los documentos de equipo adjuntos a una orden de servicio (evidencia)."""
    result = await db.execute(
        select(EquipmentDocument)
        .options(
            joinedload(EquipmentDocument.equipment),
            joinedload(EquipmentDocument.document_type),
        )
        .where(EquipmentDocument.service_order_id == order_id)
        .order_by(EquipmentDocument.created_at.desc())
    )
    return result.scalars().all()


async def update_service_order(
    db: AsyncSession, order_id: str, data: ServiceOrderUpdate
) -> ServiceOrder | None:
    result = await db.execute(
        select(ServiceOrder).where(ServiceOrder.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        return None
    ensure_order_mutable(order)
    if {"status", "started_at", "completed_at"} & data.model_fields_set:
        raise ValueError("Use las acciones de iniciar y cerrar para cambiar el ciclo de la orden")

    if "order_type" in data.model_fields_set and data.order_type != order.order_type:
        if order.status != "pending":
            raise ValueError("El tipo de orden solo puede cambiarse antes de iniciar")
        if data.order_type == "preventive":
            plan, template = await plan_for_preventive_order(db, order.equipment_id)
            order.equipment_maintenance_plan_id = plan.id
            from services.preventive_protocol_catalog import protocol_for_equipment_type
            from models.service import Service
            from models.equipment import Equipment
            equipment = await db.get(Equipment, order.equipment_id)
            service = await db.get(Service, equipment.service_id) if equipment.service_id else None
            order.preventive_protocol = (
                protocol_for_equipment_type(equipment.equipment_type_name, service.name) if service else None
            )
            existing_tasks = (await db.scalars(select(ServiceOrderTask).where(
                ServiceOrderTask.service_order_id == order.id
            ))).all()
            for task in existing_tasks:
                await db.delete(task)
            await db.flush()
            db.add_all(snapshot_tasks(order.id, template.tasks))
        elif order.order_type == "preventive":
            existing_tasks = (await db.scalars(select(ServiceOrderTask).where(
                ServiceOrderTask.service_order_id == order.id
            ))).all()
            for task in existing_tasks:
                await db.delete(task)
            order.equipment_maintenance_plan_id = None
            order.preventive_protocol = None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(order, field, value)

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.service),
            joinedload(ServiceOrder.ticket).joinedload(Ticket.reporter),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order_id)
    )
    return result.scalar_one()


async def delete_service_order(db: AsyncSession, order_id: str) -> bool:
    result = await db.execute(
        select(ServiceOrder).where(ServiceOrder.id == order_id).with_for_update(of=ServiceOrder)
    )
    order = result.scalar_one_or_none()
    if not order:
        return False
    ensure_order_mutable(order)
    if await db.scalar(select(EquipmentDocument.id).where(
        EquipmentDocument.service_order_id == order_id
    ).limit(1)):
        raise ValueError("No se puede eliminar una orden que tiene documentos adjuntos")

    await db.delete(order)
    await db.commit()
    return True


# ============================================================
# Service order tasks
# ============================================================


async def create_service_order_task(
    db: AsyncSession, order_id: str, data: ServiceOrderTaskCreate
) -> ServiceOrderTask:
    order = await db.get(ServiceOrder, order_id)
    if not order:
        raise ValueError("Orden de servicio no encontrada")
    ensure_order_mutable(order)
    if order.order_type == "preventive":
        raise ValueError("Las tareas preventivas proceden de la plantilla")
    task = ServiceOrderTask(
        id=str(uuid.uuid4()), service_order_id=order_id, **data.model_dump()
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def get_service_order_task(
    db: AsyncSession, task_id: str
) -> ServiceOrderTask | None:
    result = await db.execute(
        select(ServiceOrderTask).where(ServiceOrderTask.id == task_id)
    )
    return result.scalar_one_or_none()


async def update_service_order_task(
    db: AsyncSession, task_id: str, data: ServiceOrderTaskUpdate,
    changed_by: str | None = None,
) -> ServiceOrderTask | None:
    result = await db.execute(
        select(ServiceOrderTask).where(ServiceOrderTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        return None
    order = await db.get(ServiceOrder, task.service_order_id)
    ensure_order_mutable(order)

    if order.order_type == "preventive":
        if order.status != "in_progress":
            raise ValueError("Inicie la atención antes de diligenciar el formulario")
        if "is_completed" in data.model_fields_set:
            raise ValueError("El estado se deriva del valor o resultado registrado")
        apply_task_result(task, data, changed_by)
    else:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(task, field, value)
        if data.is_completed and not task.completed_at:
            task.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(task)
    return task


async def delete_service_order_task(db: AsyncSession, task_id: str) -> bool:
    result = await db.execute(
        select(ServiceOrderTask).where(ServiceOrderTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        return False
    order = await db.get(ServiceOrder, task.service_order_id)
    ensure_order_mutable(order)
    if order.order_type == "preventive":
        raise ValueError("No se pueden eliminar tareas copiadas del plan preventivo")

    await db.delete(task)
    await db.commit()
    return True


# ============================================================
# Calibrations
# ============================================================


async def create_calibration(
    db: AsyncSession, data: CalibrationCreate
) -> Calibration:
    calibration = Calibration(id=str(uuid.uuid4()), **data.model_dump())
    db.add(calibration)
    await db.commit()

    result = await db.execute(
        select(Calibration)
        .options(
            joinedload(Calibration.equipment),
            joinedload(Calibration.service_order),
            joinedload(Calibration.document),
        )
        .where(Calibration.id == calibration.id)
    )
    return result.scalar_one()


async def get_calibration(db: AsyncSession, calibration_id: str) -> Calibration | None:
    result = await db.execute(
        select(Calibration)
        .options(
            joinedload(Calibration.equipment),
            joinedload(Calibration.service_order),
            joinedload(Calibration.document),
        )
        .where(Calibration.id == calibration_id)
    )
    return result.scalar_one_or_none()


async def get_calibrations(
    db: AsyncSession,
    equipment_id: str | None = None,
    result: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(Calibration)
    if equipment_id:
        query = query.where(Calibration.equipment_id == equipment_id)
    if result:
        query = query.where(Calibration.result.ilike(result.strip()))

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    query_result = await db.execute(
        query.order_by(Calibration.calibration_date.desc())
        .options(
            joinedload(Calibration.equipment),
            joinedload(Calibration.service_order),
            joinedload(Calibration.document),
        )
        .offset(skip)
        .limit(limit)
    )
    return query_result.scalars().all(), total


async def update_calibration(
    db: AsyncSession, calibration_id: str, data: CalibrationUpdate
) -> Calibration | None:
    result = await db.execute(
        select(Calibration).where(Calibration.id == calibration_id)
    )
    calibration = result.scalar_one_or_none()
    if not calibration:
        return None

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(calibration, field, value)

    await db.commit()

    result = await db.execute(
        select(Calibration)
        .options(
            joinedload(Calibration.equipment),
            joinedload(Calibration.service_order),
            joinedload(Calibration.document),
        )
        .where(Calibration.id == calibration_id)
    )
    return result.scalar_one()


async def delete_calibration(db: AsyncSession, calibration_id: str) -> bool:
    result = await db.execute(
        select(Calibration).where(Calibration.id == calibration_id)
    )
    calibration = result.scalar_one_or_none()
    if not calibration:
        return False

    await db.delete(calibration)
    await db.commit()
    return True
