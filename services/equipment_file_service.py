import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from models.calibration import Calibration
from models.equipment_document import EquipmentDocument
from models.equipment_document_requirement import EquipmentDocumentRequirement
from models.equipment_document_type import EquipmentDocumentType
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.maintenance_plan_template import MaintenancePlanTemplate
from models.service_order import ServiceOrder
from models.service_order_task import ServiceOrderTask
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
    ServiceOrderClose,
    ServiceOrderCreate,
    ServiceOrderFromTicketCreate,
    ServiceOrderTaskCreate,
    ServiceOrderTaskUpdate,
    ServiceOrderUpdate,
)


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


async def get_equipment_documents(
    db: AsyncSession,
    equipment_id: str | None = None,
    document_type_id: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(EquipmentDocument)
    if equipment_id:
        query = query.where(EquipmentDocument.equipment_id == equipment_id)
    if document_type_id:
        query = query.where(EquipmentDocument.document_type_id == document_type_id)

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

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


async def delete_equipment_document(db: AsyncSession, document_id: str) -> bool:
    result = await db.execute(
        select(EquipmentDocument).where(EquipmentDocument.id == document_id)
    )
    document = result.scalar_one_or_none()
    if not document:
        return False

    await db.delete(document)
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
    db: AsyncSession, data: ServiceOrderCreate
) -> ServiceOrder:
    order_number = await _generate_order_number(db)
    tasks_data = data.tasks or []
    order_data = data.model_dump(exclude={"tasks"})

    order = ServiceOrder(id=str(uuid.uuid4()), order_number=order_number, **order_data)
    db.add(order)
    await db.flush()

    for task_data in tasks_data:
        task = ServiceOrderTask(
            id=str(uuid.uuid4()),
            service_order_id=order.id,
            **task_data.model_dump(),
        )
        db.add(task)

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket),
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
            joinedload(ServiceOrder.ticket),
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
            joinedload(ServiceOrder.ticket),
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
            joinedload(ServiceOrder.ticket),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.ticket_id == ticket_id)
        .order_by(ServiceOrder.created_at.desc())
    )
    return result.scalars().all()


async def create_service_order_from_ticket(
    db: AsyncSession,
    ticket_id: str,
    data: "ServiceOrderFromTicketCreate",
    ticket_equipment_id: str | None = None,
) -> ServiceOrder:
    """Crea una orden de servicio vinculada a un ticket.

    Si no se provee equipment_id, hereda el del ticket cuando existe.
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
        tasks=data.tasks,
    )
    return await create_service_order(db, order_data)


async def close_service_order(
    db: AsyncSession,
    order_id: str,
    data: "ServiceOrderClose",
) -> ServiceOrder:
    """Cierra una orden de servicio y, opcionalmente, el ticket vinculado.

    Calcula el tiempo de respuesta del ticket si se cierra junto con la orden.
    """
    result = await db.execute(
        select(ServiceOrder)
        .options(joinedload(ServiceOrder.ticket))
        .where(ServiceOrder.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ValueError("Orden de servicio no encontrada")

    if order.status and order.status.lower() in ("completed", "cancelled"):
        raise ValueError("La orden ya esta cerrada o cancelada")

    completed_at = data.completed_at or datetime.now(timezone.utc)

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

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket),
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

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(order, field, value)

    await db.commit()

    result = await db.execute(
        select(ServiceOrder)
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
        .where(ServiceOrder.id == order_id)
    )
    return result.scalar_one()


async def delete_service_order(db: AsyncSession, order_id: str) -> bool:
    result = await db.execute(
        select(ServiceOrder).where(ServiceOrder.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        return False

    await db.delete(order)
    await db.commit()
    return True


# ============================================================
# Service order tasks
# ============================================================


async def create_service_order_task(
    db: AsyncSession, order_id: str, data: ServiceOrderTaskCreate
) -> ServiceOrderTask:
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
    db: AsyncSession, task_id: str, data: ServiceOrderTaskUpdate
) -> ServiceOrderTask | None:
    result = await db.execute(
        select(ServiceOrderTask).where(ServiceOrderTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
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
