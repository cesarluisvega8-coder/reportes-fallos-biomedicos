from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import get_current_user, require_technician_or_higher
from core.database import get_db
from schemas.equipment import (
    EquipmentCreate,
    EquipmentListResponse,
    EquipmentResponse,
    EquipmentUpdate,
)
from services.equipment_crud_service import (
    create_equipment,
    get_equipment,
    get_equipment_by_public_identifier,
    get_equipments,
    update_equipment,
)

router = APIRouter(
    prefix="/api/equipment",
    tags=["equipment"],
    dependencies=[Depends(get_current_user)],
)



@router.get("/", response_model=EquipmentListResponse)
async def list_equipment(
    skip: int = 0,
    limit: int = Query(100, le=500),
    is_active: bool | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_equipments(
        db, skip=skip, limit=limit, is_active=is_active, search=search
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/",
    response_model=EquipmentResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_equipment_endpoint(data: EquipmentCreate, db: AsyncSession = Depends(get_db)):
    existing = await get_equipment_by_public_identifier(db, data.public_identifier)
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un equipo con ese identificador publico",
        )
    equipment = await create_equipment(db, data)
    return equipment


@router.get("/{equipment_id}", response_model=EquipmentResponse)
async def read_equipment(equipment_id: str, db: AsyncSession = Depends(get_db)):
    equipment = await get_equipment(db, equipment_id)
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return equipment


@router.patch(
    "/{equipment_id}",
    response_model=EquipmentResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_equipment_endpoint(
    equipment_id: str, data: EquipmentUpdate, db: AsyncSession = Depends(get_db)
):
    equipment = await update_equipment(db, equipment_id, data)
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return equipment
