from base64 import b64encode
from io import BytesIO

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query
from qrcode.image.svg import SvgPathFillImage
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import CurrentUser, get_current_user, require_technician_or_higher
from core.config import settings
from core.database import get_db
from schemas.equipment import (
    EquipmentCreate,
    EquipmentHeadquarterCategoriesResponse,
    EquipmentServiceCategoriesResponse,
    EquipmentInventoryByServiceResponse,
    EquipmentInventoryByTypeResponse,
    EquipmentListResponse,
    EquipmentOptionsResponse,
    EquipmentResponse,
    EquipmentUpdate,
    EquipmentTypeCategoriesResponse,
    EquipmentWithRelationsResponse,
    EquipmentPreventiveSummary,
)
from services.equipment_crud_service import (
    create_equipment,
    get_equipment,
    get_equipment_preventive_summary,
    get_equipment_by_public_identifier,
    get_equipments,
    get_equipment_type_categories,
    get_headquarter_categories,
    get_inventory_by_service,
    get_inventory_by_type,
    get_service_categories,
    update_equipment,
)
from services.equipment_type_service import get_equipment_type
from services.headquarter_service import get_headquarter
from services.location_service import get_location
from services.service_service import get_service
from services.whatsapp_equipment_qr import equipment_report_url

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
    headquarter_id: str | None = None,
    service_id: str | None = None,
    location_id: str | None = None,
    equipment_type_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_equipments(
        db,
        skip=skip,
        limit=limit,
        is_active=is_active,
        search=search,
        headquarter_id=headquarter_id,
        service_id=service_id,
        location_id=location_id,
        equipment_type_id=equipment_type_id,
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.get("/inventory/by-service", response_model=EquipmentInventoryByServiceResponse)
async def inventory_by_service(
    is_active: bool | None = True,
    db: AsyncSession = Depends(get_db),
):
    groups = await get_inventory_by_service(db, is_active=is_active)
    return {"groups": groups}


@router.get(
    "/inventory/headquarter-categories",
    response_model=EquipmentHeadquarterCategoriesResponse,
)
async def headquarter_categories(db: AsyncSession = Depends(get_db)):
    return {"groups": await get_headquarter_categories(db)}


@router.get(
    "/inventory/service-categories",
    response_model=EquipmentServiceCategoriesResponse,
)
async def service_categories(
    headquarter_id: str | None = None, db: AsyncSession = Depends(get_db)
):
    return {"groups": await get_service_categories(db, headquarter_id=headquarter_id)}


@router.get(
    "/inventory/type-categories",
    response_model=EquipmentTypeCategoriesResponse,
)
async def type_categories(db: AsyncSession = Depends(get_db)):
    return {"groups": await get_equipment_type_categories(db)}


@router.get("/inventory/by-type", response_model=EquipmentInventoryByTypeResponse)
async def inventory_by_type(
    is_active: bool | None = True,
    db: AsyncSession = Depends(get_db),
):
    groups = await get_inventory_by_type(db, is_active=is_active)
    return {"groups": groups}


@router.get("/options", response_model=EquipmentOptionsResponse)
async def equipment_options():
    return {
        "criticality": ["alta", "media", "baja"],
        "operational_status": [
            "operativo",
            "fuera_de_servicio",
            "en_mantenimiento",
            "baja",
        ],
        "ownership": ["propio", "comodato"],
        "preventive_performer": ["biomedical", "provider"],
    }


@router.post(
    "/",
    response_model=EquipmentResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_equipment_endpoint(data: EquipmentCreate, db: AsyncSession = Depends(get_db)):
    # Validar coherencia de relaciones
    await _validate_equipment_relationships(db, data)

    existing = await get_equipment_by_public_identifier(db, data.public_identifier) if hasattr(data, "public_identifier") and data.public_identifier else None
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un equipo con ese identificador publico",
        )

    try:
        equipment = await create_equipment(db, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return equipment


@router.get("/{equipment_id}", response_model=EquipmentWithRelationsResponse)
async def read_equipment(equipment_id: str, db: AsyncSession = Depends(get_db)):
    equipment = await get_equipment(db, equipment_id)
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return equipment


@router.get("/{equipment_id}/preventive-summary", response_model=EquipmentPreventiveSummary)
async def read_equipment_preventive_summary(equipment_id: str, db: AsyncSession = Depends(get_db)):
    equipment = await get_equipment(db, equipment_id)
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return await get_equipment_preventive_summary(db, equipment)


@router.get("/{equipment_id}/report-qr")
async def read_equipment_report_qr(equipment_id: str, db: AsyncSession = Depends(get_db)):
    equipment = await get_equipment(db, equipment_id)
    if not equipment or not equipment.is_active:
        raise HTTPException(status_code=404, detail="Equipo activo no encontrado")
    try:
        url = equipment_report_url(settings.whatsapp_report_number, equipment.internal_code)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    image = BytesIO()
    qrcode.make(url, image_factory=SvgPathFillImage).save(image)
    return {"url": url, "image": b64encode(image.getvalue()).decode("ascii")}


@router.patch(
    "/{equipment_id}",
    response_model=EquipmentResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_equipment_endpoint(
    equipment_id: str,
    data: EquipmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    await _validate_equipment_relationships(db, data, update=True)

    try:
        equipment = await update_equipment(
            db, equipment_id, data, changed_by=current_user.staff_profile_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not equipment:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return equipment


async def _validate_equipment_relationships(
    db: AsyncSession,
    data: EquipmentCreate | EquipmentUpdate,
    update: bool = False,
) -> None:
    """Verifica que sede, servicio, ubicación y tipo existan y sean coherentes."""
    payload = data.model_dump(exclude_unset=update)

    if "headquarter_id" in payload:
        headquarter = await get_headquarter(db, payload["headquarter_id"])
        if not headquarter:
            raise HTTPException(status_code=400, detail="Sede no encontrada")

    if "service_id" in payload:
        service = await get_service(db, payload["service_id"])
        if not service:
            raise HTTPException(status_code=400, detail="Servicio no encontrado")
        if (
            "headquarter_id" in payload
            and service.headquarter_id != payload["headquarter_id"]
        ):
            raise HTTPException(
                status_code=400, detail="El servicio no pertenece a la sede seleccionada"
            )

    if "location_id" in payload:
        location = await get_location(db, payload["location_id"])
        if not location:
            raise HTTPException(status_code=400, detail="Ubicacion no encontrada")
        if (
            "headquarter_id" in payload
            and location.headquarter_id != payload["headquarter_id"]
        ):
            raise HTTPException(
                status_code=400, detail="La ubicacion no pertenece a la sede seleccionada"
            )

    if "equipment_type_id" in payload:
        equipment_type = await get_equipment_type(db, payload["equipment_type_id"])
        if not equipment_type:
            raise HTTPException(status_code=400, detail="Tipo de equipo no encontrado")
