from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_admin
from core.database import get_db
from schemas.location import (
    LocationCreate,
    LocationListResponse,
    LocationResponse,
    LocationUpdate,
    LocationWithHeadquarterResponse,
)
from services.location_service import (
    create_location,
    get_location,
    get_locations,
    update_location,
    delete_location,
)

router = APIRouter(
    prefix="/api/locations",
    tags=["locations"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=LocationListResponse)
async def list_locations(
    skip: int = 0,
    limit: int = Query(100, le=500),
    headquarter_id: str | None = None,
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_locations(
        db, skip=skip, limit=limit, headquarter_id=headquarter_id, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=LocationResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_location_endpoint(
    data: LocationCreate, db: AsyncSession = Depends(get_db)
):
    return await create_location(db, data)


@router.get("/{location_id}", response_model=LocationWithHeadquarterResponse)
async def read_location(location_id: str, db: AsyncSession = Depends(get_db)):
    location = await get_location(db, location_id)
    if not location:
        raise HTTPException(status_code=404, detail="Ubicacion no encontrada")
    return location


@router.patch(
    "/{location_id}",
    response_model=LocationResponse,
    dependencies=[Depends(require_admin)],
)
async def update_location_endpoint(
    location_id: str, data: LocationUpdate, db: AsyncSession = Depends(get_db)
):
    location = await update_location(db, location_id, data)
    if not location:
        raise HTTPException(status_code=404, detail="Ubicacion no encontrada")
    return location
