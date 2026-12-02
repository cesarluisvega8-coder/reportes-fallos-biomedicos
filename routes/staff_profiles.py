from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import CurrentUser, get_current_user, require_admin, require_technician_or_higher
from core.database import get_db
from schemas.staff_profile import (
    StaffProfileCreate,
    StaffProfileListResponse,
    StaffProfileResponse,
    StaffProfileUpdate,
)
from services.staff_profile_service import (
    create_staff_profile,
    get_staff_profile,
    get_staff_profile_by_auth_user_id,
    get_staff_profiles,
    update_staff_profile,
)

router = APIRouter(prefix="/api/staff-profiles", tags=["staff-profiles"])


@router.get("/me", response_model=StaffProfileResponse)
async def get_current_staff_profile(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_staff_profile_by_auth_user_id(db, user.auth_user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return profile


@router.get(
    "",
    response_model=StaffProfileListResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def list_staff_profiles(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    items = await get_staff_profiles(db, skip=skip, limit=limit)
    return {"items": items, "total": len(items)}


@router.post("", response_model=StaffProfileResponse, status_code=201)
async def create_staff_profile_endpoint(
    data: StaffProfileCreate,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    existing = await get_staff_profile_by_auth_user_id(db, data.auth_user_id)
    if existing:
        raise HTTPException(
            status_code=400, detail="Ya existe un perfil para este usuario"
        )
    return await create_staff_profile(db, data)


@router.get("/{profile_id}", response_model=StaffProfileResponse)
async def read_staff_profile(
    profile_id: str,
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_staff_profile(db, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return profile


@router.patch("/{profile_id}", response_model=StaffProfileResponse)
async def update_staff_profile_endpoint(
    profile_id: str,
    data: StaffProfileUpdate,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    profile = await update_staff_profile(db, profile_id, data)
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return profile
