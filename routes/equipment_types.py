from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_admin
from core.database import get_db
from schemas.equipment_type import (
    EquipmentTypeCreate,
    EquipmentTypeListResponse,
    EquipmentTypeResponse,
    EquipmentTypeUpdate,
)
from services.equipment_type_service import (
    create_equipment_type,
    get_equipment_type,
    get_equipment_types,
    update_equipment_type,
    delete_equipment_type,
)

router = APIRouter(
    prefix="/api/equipment-types",
    tags=["equipment-types"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/", response_model=EquipmentTypeListResponse)
async def list_equipment_types(
    skip: int = 0,
    limit: int = Query(100, le=500),
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_equipment_types(
        db, skip=skip, limit=limit, is_active=is_active
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=EquipmentTypeResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_equipment_type_endpoint(
    data: EquipmentTypeCreate, db: AsyncSession = Depends(get_db)
):
    return await create_equipment_type(db, data)


@router.get("/{equipment_type_id}", response_model=EquipmentTypeResponse)
async def read_equipment_type(
    equipment_type_id: str, db: AsyncSession = Depends(get_db)
):
    equipment_type = await get_equipment_type(db, equipment_type_id)
    if not equipment_type:
        raise HTTPException(status_code=404, detail="Tipo de equipo no encontrado")
    return equipment_type


@router.patch(
    "/{equipment_type_id}",
    response_model=EquipmentTypeResponse,
    dependencies=[Depends(require_admin)],
)
async def update_equipment_type_endpoint(
    equipment_type_id: str,
    data: EquipmentTypeUpdate,
    db: AsyncSession = Depends(get_db),
):
    equipment_type = await update_equipment_type(db, equipment_type_id, data)
    if not equipment_type:
        raise HTTPException(status_code=404, detail="Tipo de equipo no encontrado")
    return equipment_type
