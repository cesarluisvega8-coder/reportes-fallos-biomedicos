from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from models.calibration import Calibration
from models.equipment import Equipment
from models.equipment_maintenance_plan import EquipmentMaintenancePlan
from models.service_order import ServiceOrder
from models.ticket import Ticket


async def get_summary_counts(db: AsyncSession) -> dict:
    """Conteos generales para el dashboard."""
    tickets_total = await db.execute(select(func.count(Ticket.id)))
    tickets_open = await db.execute(
        select(func.count(Ticket.id)).where(Ticket.status.ilike("ABIERTO"))
    )
    tickets_in_progress = await db.execute(
        select(func.count(Ticket.id)).where(Ticket.status.ilike("EN_PROGRESO"))
    )
    tickets_closed = await db.execute(
        select(func.count(Ticket.id)).where(Ticket.status.ilike("CERRADO"))
    )
    equipment_active = await db.execute(
        select(func.count(Equipment.id)).where(Equipment.is_active == True)
    )
    service_orders_total = await db.execute(select(func.count(ServiceOrder.id)))
    maintenance_plans_active = await db.execute(
        select(func.count(EquipmentMaintenancePlan.id)).where(
            EquipmentMaintenancePlan.is_active == True
        )
    )

    return {
        "tickets": {
            "total": tickets_total.scalar_one(),
            "open": tickets_open.scalar_one(),
            "in_progress": tickets_in_progress.scalar_one(),
            "closed": tickets_closed.scalar_one(),
        },
        "equipment": {"active": equipment_active.scalar_one()},
        "service_orders": {"total": service_orders_total.scalar_one()},
        "maintenance_plans": {"active": maintenance_plans_active.scalar_one()},
    }


async def get_open_tickets_by_priority(db: AsyncSession) -> list[dict]:
    """Tickets abiertos agrupados por prioridad."""
    result = await db.execute(
        select(Ticket.priority, func.count(Ticket.id))
        .where(Ticket.status.ilike("ABIERTO"))
        .group_by(Ticket.priority)
        .order_by(func.count(Ticket.id).desc())
    )
    return [
        {"priority": priority or "SIN_PRIORIDAD", "count": count}
        for priority, count in result.all()
    ]


async def get_open_service_orders(db: AsyncSession, overdue_only: bool = False) -> list[ServiceOrder]:
    """Ordenes de servicio abiertas, opcionalmente solo vencidas."""
    today = date.today()
    query = select(ServiceOrder).where(
        ServiceOrder.status.not_ilike("completed"),
        ServiceOrder.status.not_ilike("cancelled"),
    )
    if overdue_only:
        query = query.where(
            ServiceOrder.scheduled_date.is_not(None),
            ServiceOrder.scheduled_date < today,
        )
    else:
        query = query.where(
            ServiceOrder.scheduled_date.is_not(None),
            ServiceOrder.scheduled_date <= today + timedelta(days=7),
        )

    result = await db.execute(
        query.order_by(ServiceOrder.scheduled_date.asc())
        .options(
            joinedload(ServiceOrder.equipment),
            joinedload(ServiceOrder.ticket),
            joinedload(ServiceOrder.maintenance_plan),
            selectinload(ServiceOrder.tasks),
        )
    )
    return result.scalars().all()


async def get_open_service_orders_count(db: AsyncSession) -> dict:
    """Conteo de ordenes abiertas y vencidas."""
    today = date.today()
    base = select(func.count(ServiceOrder.id)).where(
        ServiceOrder.status.not_ilike("completed"),
        ServiceOrder.status.not_ilike("cancelled"),
    )

    open_total = await db.execute(base)
    overdue = await db.execute(
        base.where(
            ServiceOrder.scheduled_date.is_not(None),
            ServiceOrder.scheduled_date < today,
        )
    )
    due_this_week = await db.execute(
        base.where(
            ServiceOrder.scheduled_date.is_not(None),
            ServiceOrder.scheduled_date >= today,
            ServiceOrder.scheduled_date <= today + timedelta(days=7),
        )
    )

    return {
        "open_total": open_total.scalar_one(),
        "overdue": overdue.scalar_one(),
        "due_this_week": due_this_week.scalar_one(),
    }


async def get_response_times(db: AsyncSession) -> dict:
    """Tiempos promedio de respuesta y resolucion en horas."""
    response_avg = await db.execute(
        select(func.avg(Ticket.response_time_hours)).where(
            Ticket.response_time_hours.is_not(None)
        )
    )
    resolution_avg = await db.execute(
        select(
            func.avg(
                func.extract(
                    "epoch",
                    Ticket.closed_at - Ticket.created_at,
                )
                / 3600
            )
        ).where(Ticket.closed_at.is_not(None), Ticket.created_at.is_not(None))
    )

    return {
        "response_time_hours_avg": round(response_avg.scalar_one() or 0, 2),
        "resolution_time_hours_avg": round(resolution_avg.scalar_one() or 0, 2),
    }


async def get_maintenance_due(db: AsyncSession, days_ahead: int = 30) -> list[EquipmentMaintenancePlan]:
    """Planes de mantenimiento con next_due_date vencida o proxima."""
    today = date.today()
    due_before = today + timedelta(days=days_ahead)

    result = await db.execute(
        select(EquipmentMaintenancePlan)
        .where(
            EquipmentMaintenancePlan.is_active == True,
            EquipmentMaintenancePlan.next_due_date.is_not(None),
            EquipmentMaintenancePlan.next_due_date <= due_before,
        )
        .order_by(EquipmentMaintenancePlan.next_due_date.asc())
    )
    return result.scalars().all()


async def get_maintenance_due_count(db: AsyncSession) -> dict:
    """Conteo de planes vencidos y proximos."""
    today = date.today()
    base = select(func.count(EquipmentMaintenancePlan.id)).where(
        EquipmentMaintenancePlan.is_active == True,
        EquipmentMaintenancePlan.next_due_date.is_not(None),
    )

    overdue = await db.execute(base.where(EquipmentMaintenancePlan.next_due_date < today))
    due_this_month = await db.execute(
        base.where(
            EquipmentMaintenancePlan.next_due_date >= today,
            EquipmentMaintenancePlan.next_due_date <= today + timedelta(days=30),
        )
    )

    return {
        "overdue": overdue.scalar_one(),
        "due_this_month": due_this_month.scalar_one(),
    }


async def get_calibration_status(db: AsyncSession) -> dict:
    """Conteo de calibraciones por resultado y proximas a vencer."""
    today = date.today()

    by_result = await db.execute(
        select(Calibration.result, func.count(Calibration.id))
        .group_by(Calibration.result)
    )

    upcoming_expiry = await db.execute(
        select(func.count(Calibration.id)).where(
            Calibration.next_calibration_date.is_not(None),
            Calibration.next_calibration_date <= today + timedelta(days=30),
        )
    )

    return {
        "by_result": {
            result: count for result, count in by_result.all() if result
        },
        "upcoming_expiry": upcoming_expiry.scalar_one(),
    }
