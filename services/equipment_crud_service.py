import uuid

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from models.equipment import Equipment
from models.equipment_assignment import EquipmentAssignment
from models.headquarter import Headquarter
from models.location import Location
from models.service import Service
from models.equipment_type import EquipmentType
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.service_order import ServiceOrder
from models.maintenance_plan_template import MaintenancePlanTemplate
from schemas.equipment import EquipmentCreate, EquipmentUpdate
from services.equipment_type_service import get_equipment_type, get_next_internal_code
from services.equipment_status_history_service import record_equipment_status_change


async def create_equipment(db: AsyncSession, data: EquipmentCreate) -> Equipment:
    equipment_type = await get_equipment_type(db, data.equipment_type_id)
    if not equipment_type:
        raise ValueError("Tipo de equipo no encontrado")

    from services.preventive_plan_service import validate_equipment_template
    if data.maintenance_plan_template_id:
        await validate_equipment_template(
            db, data.maintenance_plan_template_id, data.equipment_type_id, data.service_id,
        )

    internal_code, _ = await get_next_internal_code(db, data.equipment_type_id)
    public_identifier = f"EQ-{uuid.uuid4().hex[:8].upper()}"
    location_name = data.location_name
    if not location_name and data.location_id:
        legacy_location = await db.get(Location, data.location_id)
        if not legacy_location:
            raise ValueError("Ubicación no encontrada")
        location_name = legacy_location.name

    equipment = Equipment(
        id=str(uuid.uuid4()),
        internal_code=internal_code,
        public_identifier=public_identifier,
        name=data.name,
        equipment_type_id=data.equipment_type_id,
        equipment_type_name=equipment_type.name,
        headquarter_id=data.headquarter_id,
        service_id=data.service_id,
        location_id=data.location_id,
        location_name=location_name,
        criticality=data.criticality,
        operational_status=data.operational_status,
        ownership=data.ownership,
        manufacturer=data.manufacturer,
        model=data.model,
        serial_number=data.serial_number,
        inventory_number=data.inventory_number,
        maintenance_frequency_months=data.maintenance_frequency_months,
        invima_registration=data.invima_registration,
        invima_risk_class=data.invima_risk_class,
        requires_calibration=data.requires_calibration,
        preventive_performer=data.preventive_performer,
        preventive_performer_name=data.preventive_performer_name,
        contract_reference=data.contract_reference,
        acquisition_date=data.acquisition_date,
        warranty_end_date=data.warranty_end_date,
        is_active=data.is_active,
    )
    db.add(equipment)
    await db.flush()

    # Crear asignación vigente inicial
    assignment = EquipmentAssignment(
        id=str(uuid.uuid4()),
        equipment_id=equipment.id,
        service_id=data.service_id,
        location_id=data.location_id,
    )
    db.add(assignment)

    if data.maintenance_plan_template_id:
        from datetime import date
        db.add(EquipmentMaintenancePlan(
            id=str(uuid.uuid4()), equipment_id=equipment.id,
            plan_template_id=data.maintenance_plan_template_id,
            start_date=date.today(), next_due_date=None, is_active=True,
        ))
    await db.commit()
    await db.refresh(equipment)
    return equipment


async def get_equipment_preventive_summary(db: AsyncSession, equipment: Equipment) -> dict:
    plan = await db.scalar(select(EquipmentMaintenancePlan).where(
        EquipmentMaintenancePlan.equipment_id == equipment.id,
        EquipmentMaintenancePlan.is_active.is_(True),
    ))
    template = await db.get(MaintenancePlanTemplate, plan.plan_template_id) if plan else None
    last = await db.scalar(select(func.max(ServiceOrder.completed_at)).where(
        ServiceOrder.equipment_id == equipment.id,
        ServiceOrder.order_type == "preventive",
        ServiceOrder.status == "completed",
    ))
    from services.preventive_protocol_catalog import protocol_for_equipment_type
    scoped_plan = template if template and template.service_id == equipment.service_id else None
    return {
        "protocol": protocol_for_equipment_type(equipment.equipment_type_name, equipment.service.name)
            if scoped_plan and equipment.service else None,
        "plan_name": scoped_plan.name if scoped_plan else None,
        "plan_template_id": template.id if template else None,
        "last_maintenance_date": last.date() if last else None,
        "next_due_date": plan.next_due_date if plan else None,
    }


async def get_equipment(db: AsyncSession, equipment_id: str) -> Equipment | None:
    result = await db.execute(
        select(Equipment)
        .options(
            joinedload(Equipment.equipment_type),
            joinedload(Equipment.headquarter),
            joinedload(Equipment.service),
            joinedload(Equipment.location),
        )
        .where(Equipment.id == equipment_id)
    )
    return result.scalar_one_or_none()


async def get_equipment_by_public_identifier(
    db: AsyncSession, public_identifier: str
) -> Equipment | None:
    result = await db.execute(
        select(Equipment).where(Equipment.public_identifier == public_identifier)
    )
    return result.scalar_one_or_none()


async def get_equipment_by_internal_code(
    db: AsyncSession, internal_code: str
) -> Equipment | None:
    result = await db.execute(
        select(Equipment).where(Equipment.internal_code == internal_code.upper().strip())
    )
    return result.scalar_one_or_none()


async def get_equipments(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
    search: str | None = None,
    headquarter_id: str | None = None,
    service_id: str | None = None,
    location_id: str | None = None,
    equipment_type_id: str | None = None,
):
    query = select(Equipment)

    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)
    if headquarter_id:
        query = query.where(Equipment.headquarter_id == headquarter_id)
    if service_id:
        query = query.where(Equipment.service_id == service_id)
    if location_id:
        query = query.where(Equipment.location_id == location_id)
    if equipment_type_id:
        query = query.where(Equipment.equipment_type_id == equipment_type_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            (Equipment.name.ilike(pattern))
            | (Equipment.internal_code.ilike(pattern))
            | (Equipment.public_identifier.ilike(pattern))
            | (Equipment.model.ilike(pattern))
            | (Equipment.manufacturer.ilike(pattern))
            | (Equipment.serial_number.ilike(pattern))
        )

    total_result = await db.execute(select(query.subquery().c.id))
    total = len(total_result.all())

    result = await db.execute(
        query.order_by(Equipment.internal_code.asc()).offset(skip).limit(limit)
    )
    items = result.scalars().all()
    return items, total


async def update_equipment(
    db: AsyncSession,
    equipment_id: str,
    data: EquipmentUpdate,
    changed_by: str | None = None,
) -> Equipment | None:
    equipment = await get_equipment(db, equipment_id)
    if not equipment:
        return None

    update_data = data.model_dump(exclude_unset=True)
    new_operational_status = update_data.get("operational_status")
    previous_operational_status = equipment.operational_status

    # Si cambia el tipo de equipo, sincronizar el nombre denormalizado
    if "equipment_type_id" in update_data:
        equipment_type = await get_equipment_type(db, update_data["equipment_type_id"])
        if not equipment_type:
            raise ValueError("Tipo de equipo no encontrado")
        equipment.equipment_type_name = equipment_type.name

    for field, value in update_data.items():
        setattr(equipment, field, value)

    if "equipment_type_id" in update_data or "service_id" in update_data:
        from services.preventive_plan_service import reconcile_equipment
        await reconcile_equipment(db, equipment)

    # Registrar cambio de estado operativo en el histórico
    if new_operational_status and new_operational_status != previous_operational_status:
        await record_equipment_status_change(
            db,
            equipment_id=equipment_id,
            new_status=new_operational_status,
            changed_by=changed_by,
            notes="Cambio manual de estado operativo",
        )

    # Si cambia servicio o ubicación, actualizar asignación vigente
    if "service_id" in update_data or "location_id" in update_data:
        from services.equipment_service import get_current_assignment

        assignment = await get_current_assignment(db, equipment.id)
        if assignment:
            if "service_id" in update_data:
                assignment.service_id = update_data["service_id"]
            if "location_id" in update_data:
                assignment.location_id = update_data["location_id"]
        else:
            new_assignment = EquipmentAssignment(
                id=str(uuid.uuid4()),
                equipment_id=equipment.id,
                service_id=equipment.service_id,
                location_id=equipment.location_id,
            )
            db.add(new_assignment)

    await db.commit()
    await db.refresh(equipment)
    return equipment


async def get_inventory_by_service(
    db: AsyncSession, is_active: bool | None = True
) -> list[dict]:
    """Devuelve equipos agrupados por sede → servicio."""
    from sqlalchemy import func as sa_func

    query = select(Equipment)
    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)

    result = await db.execute(
        query.order_by(
            Equipment.headquarter_id, Equipment.service_id, Equipment.internal_code
        )
    )
    items = result.scalars().all()

    groups: dict[tuple[str, str], dict] = {}
    for eq in items:
        key = (eq.headquarter_id, eq.service_id)
        if key not in groups:
            groups[key] = {
                "headquarter_id": eq.headquarter_id,
                "headquarter_name": eq.headquarter.name if eq.headquarter else "",
                "service_id": eq.service_id,
                "service_name": eq.service.name if eq.service else "",
                "equipment_count": 0,
                "equipment": [],
            }
        groups[key]["equipment"].append(eq)
        groups[key]["equipment_count"] += 1

    return list(groups.values())


async def get_inventory_by_type(
    db: AsyncSession, is_active: bool | None = True
) -> list[dict]:
    """Devuelve equipos agrupados por sede → tipo de equipo."""
    query = select(Equipment)
    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)

    result = await db.execute(
        query.order_by(
            Equipment.headquarter_id,
            Equipment.equipment_type_id,
            Equipment.internal_code,
        )
    )
    items = result.scalars().all()

    groups: dict[tuple[str, str], dict] = {}
    for eq in items:
        key = (eq.headquarter_id, eq.equipment_type_id)
        if key not in groups:
            groups[key] = {
                "headquarter_id": eq.headquarter_id,
                "headquarter_name": eq.headquarter.name if eq.headquarter else "",
                "equipment_type_id": eq.equipment_type_id,
                "equipment_type_name": eq.equipment_type_name,
                "equipment_count": 0,
                "equipment": [],
            }
        groups[key]["equipment"].append(eq)
        groups[key]["equipment_count"] += 1

    return list(groups.values())


async def get_service_categories(
    db: AsyncSession, is_active: bool | None = True, headquarter_id: str | None = None
) -> list[dict]:
    """Return compact service cards without loading every equipment row."""
    query = (
        select(
            Headquarter.id.label("headquarter_id"),
            Headquarter.name.label("headquarter_name"),
            Service.id.label("service_id"),
            Service.name.label("service_name"),
            func.count(Equipment.id).label("equipment_count"),
            func.count(
                case((Equipment.operational_status == "fuera_de_servicio", 1))
            ).label("out_of_service_count"),
            func.count(case((Equipment.criticality == "alta", 1))).label(
                "high_criticality_count"
            ),
        )
        .join(Equipment, Equipment.service_id == Service.id)
        .join(Headquarter, Headquarter.id == Equipment.headquarter_id)
        .group_by(Headquarter.id, Headquarter.name, Service.id, Service.name)
        .order_by(Headquarter.name, Service.name)
    )
    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)
    if headquarter_id:
        query = query.where(Equipment.headquarter_id == headquarter_id)

    result = await db.execute(query)
    return [dict(row) for row in result.mappings().all()]


async def get_headquarter_categories(
    db: AsyncSession, is_active: bool | None = True
) -> list[dict]:
    """Return headquarter cards: one card per headquarter with service count."""
    subquery = select(
        Equipment.headquarter_id.label("headquarter_id"),
        func.count(Equipment.id).label("equipment_count"),
        func.count(func.distinct(Equipment.service_id)).label("service_count"),
        func.count(
            case((Equipment.operational_status == "fuera_de_servicio", 1))
        ).label("out_of_service_count"),
        func.count(case((Equipment.criticality == "alta", 1))).label(
            "high_criticality_count"
        ),
    ).group_by(Equipment.headquarter_id)
    if is_active is not None:
        subquery = subquery.where(Equipment.is_active == is_active)
    subquery = subquery.subquery()

    query = (
        select(
            Headquarter.id.label("headquarter_id"),
            Headquarter.name.label("headquarter_name"),
            func.coalesce(subquery.c.service_count, 0).label("service_count"),
            func.coalesce(subquery.c.equipment_count, 0).label("equipment_count"),
            func.coalesce(subquery.c.out_of_service_count, 0).label(
                "out_of_service_count"
            ),
            func.coalesce(subquery.c.high_criticality_count, 0).label(
                "high_criticality_count"
            ),
        )
        .select_from(Headquarter)
        .outerjoin(subquery, subquery.c.headquarter_id == Headquarter.id)
        .order_by(Headquarter.name)
    )

    result = await db.execute(query)
    return [dict(row) for row in result.mappings().all()]


async def get_equipment_type_categories(
    db: AsyncSession, is_active: bool | None = True
) -> list[dict]:
    """Return compact equipment-family cards without loading equipment rows."""
    query = (
        select(
            Headquarter.id.label("headquarter_id"),
            Headquarter.name.label("headquarter_name"),
            EquipmentType.id.label("equipment_type_id"),
            EquipmentType.name.label("equipment_type_name"),
            func.count(Equipment.id).label("equipment_count"),
            func.count(
                case((Equipment.operational_status == "fuera_de_servicio", 1))
            ).label("out_of_service_count"),
            func.count(case((Equipment.criticality == "alta", 1))).label(
                "high_criticality_count"
            ),
        )
        .join(Equipment, Equipment.equipment_type_id == EquipmentType.id)
        .join(Headquarter, Headquarter.id == Equipment.headquarter_id)
        .group_by(
            Headquarter.id,
            Headquarter.name,
            EquipmentType.id,
            EquipmentType.name,
        )
        .order_by(Headquarter.name, EquipmentType.name)
    )
    if is_active is not None:
        query = query.where(Equipment.is_active == is_active)

    result = await db.execute(query)
    return [dict(row) for row in result.mappings().all()]
