from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_admin
from core.database import get_db
from schemas.headquarter import (
    HeadquarterCreate,
    HeadquarterListResponse,
    HeadquarterResponse,
    HeadquarterUpdate,
)
from services.headquarter_service import (
    create_headquarter,
    get_headquarter,
    get_headquarters,
    update_headquarter,
    delete_headquarter,
)

router = APIRouter(
    prefix="/api/headquarters",
    tags=["headquarters"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=HeadquarterListResponse)
async def list_headquarters(
    skip: int = 0,
    limit: int = Query(100, le=500),
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_headquarters(db, skip=skip, limit=limit, is_active=is_active)
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=HeadquarterResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_headquarter_endpoint(
    data: HeadquarterCreate, db: AsyncSession = Depends(get_db)
):
    return await create_headquarter(db, data)


@router.get("/{headquarter_id}", response_model=HeadquarterResponse)
async def read_headquarter(
    headquarter_id: str, db: AsyncSession = Depends(get_db)
):
    headquarter = await get_headquarter(db, headquarter_id)
    if not headquarter:
        raise HTTPException(status_code=404, detail="Sede no encontrada")
    return headquarter


@router.patch(
    "/{headquarter_id}",
    response_model=HeadquarterResponse,
    dependencies=[Depends(require_admin)],
)
async def update_headquarter_endpoint(
    headquarter_id: str,
    data: HeadquarterUpdate,
    db: AsyncSession = Depends(get_db),
):
    headquarter = await update_headquarter(db, headquarter_id, data)
    if not headquarter:
        raise HTTPException(status_code=404, detail="Sede no encontrada")
    return headquarter
