"""Plantillas por tipo/servicio y copia estable del checklist a cada OS."""
import calendar
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models.equipment import Equipment
from models.equipment_type import EquipmentType
from models.service import Service
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.maintenance_plan_template import MaintenancePlanTemplate
from models.maintenance_plan_template_task import MaintenancePlanTemplateTask
from models.preventive_service_equipment_type import PreventiveServiceEquipmentType
from models.service_order_task import ServiceOrderTask
from schemas.maintenance_plan import MaintenancePlanTemplateCreate, MaintenancePlanTemplateTaskCreate
from schemas.service_order import ServiceOrderTaskUpdate
from services.preventive_protocol_catalog import protocol_for_equipment_type, protocol_for_service


def choose_template(templates, equipment_type_id: str, service_id: str | None):
    eligible = [t for t in templates if t.is_active and t.equipment_type_id == equipment_type_id
                and service_id is not None and t.service_id == service_id]
    return eligible[0] if eligible else None


async def validate_equipment_template(db: AsyncSession, template_id: str,
                                      equipment_type_id: str, service_id: str) -> MaintenancePlanTemplate:
    template = await db.get(MaintenancePlanTemplate, template_id)
    if not template or not template.is_active or (
        template.equipment_type_id != equipment_type_id or template.service_id != service_id
    ):
        raise ValueError("El plan preventivo no está activo o no corresponde al servicio y tipo del equipo")
    return template


def should_replace_plan(existing_template, target) -> bool:
    return target is not None or (existing_template is not None and existing_template.equipment_type_id is not None)


def next_due(day: date) -> date:
    month = day.month + 6
    year = day.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def snapshot_tasks(order_id: str, template_tasks) -> list[ServiceOrderTask]:
    return [ServiceOrderTask(
        id=str(uuid.uuid4()), service_order_id=order_id, description=t.description,
        task_kind=t.task_kind, unit=t.unit, source_reference=t.source_reference,
        order_index=t.order_index, is_completed=False, result=None, measured_value=None, notes=None,
    ) for t in sorted(template_tasks, key=lambda t: t.order_index)]


def apply_task_result(task: ServiceOrderTask, data: ServiceOrderTaskUpdate, changed_by: str | None):
    values = data.model_dump(exclude_unset=True)
    if task.task_kind == "verification" and values.get("measured_value"):
        raise ValueError("Una verificación no registra valores de medición")
    if task.task_kind == "measurement" and values.get("result") == "pass" and not (
        values.get("measured_value") or task.measured_value
    ):
        raise ValueError("Registre un valor antes de marcar la medición como pasa")
    for key in ("result", "measured_value", "notes"):
        if key in values:
            setattr(task, key, values[key])
    if task.task_kind == "measurement" and task.result != "not_applicable":
        task.is_completed = bool(task.measured_value and task.measured_value.strip())
    else:
        task.is_completed = task.result is not None
    task.completed_at = datetime.now(timezone.utc) if task.is_completed else None
    task.completed_by = changed_by if task.is_completed else None


async def list_templates(db: AsyncSession):
    rows = await db.scalars(select(MaintenancePlanTemplate).order_by(MaintenancePlanTemplate.name))
    return list(rows.all())


async def list_preventive_service_catalog(db: AsyncSession) -> dict:
    links = await db.execute(
        select(PreventiveServiceEquipmentType.service_id, EquipmentType.id, EquipmentType.name, Service.name)
        .select_from(PreventiveServiceEquipmentType)
        .join(EquipmentType, EquipmentType.id == PreventiveServiceEquipmentType.equipment_type_id)
        .join(Service, Service.id == PreventiveServiceEquipmentType.service_id)
    )
    services = (await db.scalars(select(Service))).all()
    catalog = {
        service.id: {
            "protocol": protocol_for_service(service.name),
            "equipment_type_ids": [],
            "protocol_by_type": {},
        } for service in services
    }
    for service_id, type_id, type_name, service_name in links:
        scope = catalog[service_id]
        scope["equipment_type_ids"].append(type_id)
        scope["protocol_by_type"][type_id] = protocol_for_equipment_type(type_name, service_name)
    return catalog


async def link_preventive_equipment_type(db: AsyncSession, service_id: str, equipment_type_id: str,
                                         source_plan_id: str | None = None):
    service = await db.get(Service, service_id)
    if not service or not service.is_active:
        raise ValueError("Seleccione un servicio activo")
    equipment_type = await db.get(EquipmentType, equipment_type_id)
    if not equipment_type or not equipment_type.is_active:
        raise ValueError("Seleccione un tipo de equipo activo del catálogo")
    if source_plan_id:
        source = await db.get(MaintenancePlanTemplate, source_plan_id, with_for_update=True)
        if not source or not (
            source.is_active and source.service_id and source.service_id != service_id
            and source.equipment_type_id == equipment_type_id and source.tasks
        ):
            raise ValueError("Seleccione un plan activo de otro servicio para el mismo tipo de equipo")

    await db.execute(
        insert(PreventiveServiceEquipmentType)
        .values(service_id=service_id, equipment_type_id=equipment_type_id)
        .on_conflict_do_nothing()
    )
    if not source_plan_id:
        await db.commit()
        return

    name = f"{equipment_type.name} · {service.name} · Preventivo semestral"[:200]
    if await db.scalar(select(MaintenancePlanTemplate.id).where(MaintenancePlanTemplate.name == name)):
        name = f"{name[:189]} · {uuid.uuid4().hex[:8]}"
    await save_template(db, MaintenancePlanTemplateCreate(
        name=name, service_id=service_id, equipment_type_id=equipment_type_id,
        description=source.description,
        tasks=[MaintenancePlanTemplateTaskCreate.model_validate(task, from_attributes=True) for task in source.tasks],
    ))


async def save_template(db: AsyncSession, data: MaintenancePlanTemplateCreate,
                        template_id: str | None = None):
    equipment_type = await db.get(EquipmentType, data.equipment_type_id)
    if not equipment_type:
        raise ValueError("Tipo de equipo no encontrado")
    service = await db.get(Service, data.service_id)
    if not service:
        raise ValueError("Servicio no encontrado")
    if not await db.get(
        PreventiveServiceEquipmentType, (data.service_id, data.equipment_type_id),
        with_for_update=template_id is None,
    ):
        raise ValueError("Vincule primero este tipo de equipo al servicio")
    if template_id is None and (not service.is_active or not equipment_type.is_active):
        raise ValueError("El servicio y el tipo de equipo deben estar activos para crear un plan")
    duplicate = await db.scalar(select(MaintenancePlanTemplate.id).where(
        MaintenancePlanTemplate.equipment_type_id == data.equipment_type_id,
        MaintenancePlanTemplate.service_id == data.service_id,
        MaintenancePlanTemplate.id != template_id if template_id else MaintenancePlanTemplate.id.is_not(None),
    ))
    if duplicate:
        raise ValueError("Ya existe una plantilla para este tipo y servicio")
    if template_id:
        template = await db.scalar(select(MaintenancePlanTemplate)
                                   .where(MaintenancePlanTemplate.id == template_id).with_for_update())
        if not template:
            raise ValueError("Plantilla no encontrada")
        if template.equipment_type_id != data.equipment_type_id:
            raise ValueError("No se puede cambiar el tipo de una plantilla existente")
        if template.service_id != data.service_id:
            raise ValueError("No se puede cambiar el servicio de una plantilla existente")
        # Cargar tareas antes de reemplazar sin disparar lazy-load en sesión async.
        await db.refresh(template, ["tasks"])
    else:
        template = MaintenancePlanTemplate(id=str(uuid.uuid4()))
        db.add(template)
    for field, value in data.model_dump(exclude={"tasks"}).items():
        setattr(template, field, value)
    template.tasks = [MaintenancePlanTemplateTask(
        id=str(uuid.uuid4()), **task.model_dump()
    ) for task in data.tasks]
    await db.flush()
    await reconcile_type(db, template.equipment_type_id)
    await db.commit()
    return template


async def reconcile_equipment(db: AsyncSession, equipment: Equipment, templates=None) -> EquipmentMaintenancePlan | None:
    if templates is None:
        templates = await list_templates(db)
    target = choose_template(templates, equipment.equipment_type_id, equipment.service_id)
    existing = await db.scalar(select(EquipmentMaintenancePlan).where(
        EquipmentMaintenancePlan.equipment_id == equipment.id,
        EquipmentMaintenancePlan.is_active.is_(True),
    ).with_for_update())
    if existing and target and existing.plan_template_id == target.id:
        return existing
    previous = next((t for t in templates if existing and t.id == existing.plan_template_id), None)
    if existing and not should_replace_plan(previous, target):
        return None
    if existing:
        existing.is_active = False
        await db.flush()
    if not target:
        return None
    plan = EquipmentMaintenancePlan(
        id=str(uuid.uuid4()), equipment_id=equipment.id, plan_template_id=target.id,
        start_date=date.today(), next_due_date=None, is_active=True,
    )
    db.add(plan)
    return plan


async def reconcile_type(db: AsyncSession, equipment_type_id: str):
    templates = await list_templates(db)
    equipment = await db.scalars(select(Equipment).where(Equipment.equipment_type_id == equipment_type_id))
    for asset in equipment:
        await reconcile_equipment(db, asset, templates)


async def plan_for_preventive_order(db: AsyncSession, equipment_id: str):
    equipment = await db.get(Equipment, equipment_id)
    if not equipment:
        raise ValueError("Equipo no encontrado")
    plan = await reconcile_equipment(db, equipment)
    if not plan:
        raise ValueError("Configure un plan preventivo para este tipo de equipo antes de crear la orden")
    template = await db.scalar(select(MaintenancePlanTemplate).options(
        selectinload(MaintenancePlanTemplate.tasks)
    ).where(MaintenancePlanTemplate.id == plan.plan_template_id))
    if not template or not template.is_active or not template.tasks:
        raise ValueError("La plantilla preventiva no tiene tareas vigentes")
    return plan, template
