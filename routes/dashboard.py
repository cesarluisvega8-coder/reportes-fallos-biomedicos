from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user
from core.database import get_db
from schemas.maintenance_plan import EquipmentMaintenancePlanResponse
from schemas.service_order import ServiceOrderResponse
from services.dashboard_service import (
    get_calibration_status,
    get_maintenance_due,
    get_maintenance_due_count,
    get_open_service_orders,
    get_open_service_orders_count,
    get_open_tickets_by_priority,
    get_response_times,
    get_summary_counts,
)

router = APIRouter(
    prefix="/api/dashboard",
    tags=["dashboard"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/summary")
async def dashboard_summary(db: AsyncSession = Depends(get_db)):
    counts = await get_summary_counts(db)
    work_counts = await get_open_service_orders_count(db)
    maintenance_counts = await get_maintenance_due_count(db)
    calibration_status = await get_calibration_status(db)
    return {
        "counts": counts,
        "work": work_counts,
        "maintenance": maintenance_counts,
        "calibrations": calibration_status,
    }


@router.get("/tickets-by-priority")
async def tickets_by_priority(db: AsyncSession = Depends(get_db)):
    return {"items": await get_open_tickets_by_priority(db)}


@router.get("/open-work", response_model=list[ServiceOrderResponse])
async def open_work(
    overdue_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    return await get_open_service_orders(db, overdue_only=overdue_only)


@router.get("/response-times")
async def response_times(db: AsyncSession = Depends(get_db)):
    return await get_response_times(db)


@router.get("/maintenance-due", response_model=list[EquipmentMaintenancePlanResponse])
async def maintenance_due(
    days_ahead: int = Query(30, ge=0, le=365),
    db: AsyncSession = Depends(get_db),
):
    return await get_maintenance_due(db, days_ahead=days_ahead)
