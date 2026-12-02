from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_admin
from core.database import get_db
from schemas.service import (
    ServiceCreate,
    ServiceListResponse,
    ServiceResponse,
    ServiceUpdate,
    ServiceWithHeadquarterResponse,
)
from services.service_service import (
    create_service,
    get_service,
    get_services,
    update_service,
    delete_service,
)

router = APIRouter(
    prefix="/api/services",
    tags=["services"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=ServiceListResponse)
async def list_services(
    skip: int = 0,
    limit: int = Query(100, le=500),
    headquarter_id: str | None = None,
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_services(
        db, skip=skip, limit=limit, headquarter_id=headquarter_id, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=ServiceResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_service_endpoint(
    data: ServiceCreate, db: AsyncSession = Depends(get_db)
):
    return await create_service(db, data)


@router.get("/{service_id}", response_model=ServiceWithHeadquarterResponse)
async def read_service(service_id: str, db: AsyncSession = Depends(get_db)):
    service = await get_service(db, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Servicio no encontrado")
    return service


@router.patch(
    "/{service_id}",
    response_model=ServiceResponse,
    dependencies=[Depends(require_admin)],
)
async def update_service_endpoint(
    service_id: str, data: ServiceUpdate, db: AsyncSession = Depends(get_db)
):
    service = await update_service(db, service_id, data)
    if not service:
        raise HTTPException(status_code=404, detail="Servicio no encontrado")
    return service
