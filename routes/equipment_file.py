from pathlib import PurePosixPath
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from httpx import HTTPError
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import CurrentUser, get_current_user, require_admin, require_technician_or_higher
from core.config import settings
from core.database import get_db
from schemas.calibration import (
    CalibrationCreate,
    CalibrationListResponse,
    CalibrationResponse,
    CalibrationUpdate,
)
from schemas.equipment_document import (
    EquipmentDocumentCreate,
    EquipmentDocumentListResponse,
    EquipmentDocumentRequirementCreate,
    EquipmentDocumentRequirementListResponse,
    EquipmentDocumentRequirementResponse,
    EquipmentDocumentRequirementUpdate,
    EquipmentDocumentResponse,
    EquipmentDocumentTypeCreate,
    EquipmentDocumentTypeListResponse,
    EquipmentDocumentTypeResponse,
    EquipmentDocumentTypeUpdate,
    EquipmentDocumentUpdate,
)
from schemas.maintenance_plan import (
    EquipmentMaintenancePlanCreate,
    EquipmentMaintenancePlanListResponse,
    EquipmentMaintenancePlanResponse,
    EquipmentMaintenancePlanUpdate,
    MaintenancePlanTemplateCreate,
    PreventiveEquipmentTypeLinkRequest,
    MaintenancePlanTemplateListResponse,
    MaintenancePlanTemplateResponse,
)
from services.preventive_plan_service import (
    link_preventive_equipment_type, list_preventive_service_catalog, list_templates, save_template,
)
from schemas.equipment_status_history import (
    EquipmentStatusHistoryListResponse,
)
from schemas.service_order import (
    ServiceReport,
    ServiceOrderClose,
    ServiceOrderCreate,
    ServiceOrderListResponse,
    ServiceOrderResponse,
    ServiceOrderTaskCreate,
    ServiceOrderTaskResponse,
    ServiceOrderTaskUpdate,
    ServiceOrderUpdate,
)
from schemas.service_order_phase import (
    ServiceOrderPhaseCreate,
    ServiceOrderPhaseListResponse,
    ServiceOrderPhaseResponse,
    ServiceOrderPhaseUpdate,
)
from services.equipment_file_service import (
    close_service_order,
    create_calibration,
    create_document_requirement,
    create_document_type,
    create_direct_equipment_document,
    create_equipment_document,
    create_equipment_maintenance_plan,
    create_service_order,
    create_service_order_document,
    create_service_order_task,
    delete_calibration,
    delete_document_requirement,
    delete_equipment_document,
    delete_equipment_maintenance_plan,
    delete_service_order,
    delete_service_order_task,
    get_calibration,
    get_calibrations,
    get_document_requirement,
    get_document_requirements_by_equipment,
    get_document_type,
    get_document_types,
    get_equipment_document,
    get_equipment_documents,
    get_equipment_documents_by_service_order,
    get_equipment_maintenance_plan,
    get_equipment_maintenance_plans,
    get_service_order,
    get_service_order_task,
    get_service_orders,
    list_order_phases,
    finish_order_phase,
    update_order_phase,
    save_service_report,
    start_service_order,
    start_order_phase,
    update_calibration,
    update_document_requirement,
    update_document_type,
    update_equipment_document,
    update_equipment_maintenance_plan,
    update_service_order,
    update_service_order_task,
)
from services.storage_service import MAX_ATTACHMENT_BYTES, download_private_object
from services.equipment_status_history_service import (
    get_current_downtime_event,
    get_downtime_history,
    get_equipment_status_history,
)

DOCUMENT_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods",
    ".txt", ".csv", ".jpg", ".jpeg", ".png",
}


router = APIRouter(
    prefix="/api/equipment-file",
    tags=["equipment-file"],
    dependencies=[Depends(get_current_user)],
)


# ============================================================
# Document types
# ============================================================


@router.get("/document-types", response_model=EquipmentDocumentTypeListResponse)
async def list_document_types(
    skip: int = 0,
    limit: int = Query(100, le=500),
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_document_types(db, skip=skip, limit=limit, is_active=is_active)
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/document-types",
    response_model=EquipmentDocumentTypeResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def create_document_type_endpoint(
    data: EquipmentDocumentTypeCreate, db: AsyncSession = Depends(get_db)
):
    return await create_document_type(db, data)


@router.get("/document-types/{document_type_id}", response_model=EquipmentDocumentTypeResponse)
async def read_document_type(document_type_id: str, db: AsyncSession = Depends(get_db)):
    document_type = await get_document_type(db, document_type_id)
    if not document_type:
        raise HTTPException(status_code=404, detail="Tipo de documento no encontrado")
    return document_type


@router.patch(
    "/document-types/{document_type_id}",
    response_model=EquipmentDocumentTypeResponse,
    dependencies=[Depends(require_admin)],
)
async def update_document_type_endpoint(
    document_type_id: str, data: EquipmentDocumentTypeUpdate, db: AsyncSession = Depends(get_db)
):
    document_type = await update_document_type(db, document_type_id, data)
    if not document_type:
        raise HTTPException(status_code=404, detail="Tipo de documento no encontrado")
    return document_type


# ============================================================
# Document requirements
# ============================================================


@router.get(
    "/equipment/{equipment_id}/document-requirements",
    response_model=EquipmentDocumentRequirementListResponse,
)
async def list_document_requirements_by_equipment(
    equipment_id: str, db: AsyncSession = Depends(get_db)
):
    items = await get_document_requirements_by_equipment(db, equipment_id)
    return {"items": items, "total": len(items)}


@router.post(
    "/document-requirements",
    response_model=EquipmentDocumentRequirementResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_document_requirement_endpoint(
    data: EquipmentDocumentRequirementCreate, db: AsyncSession = Depends(get_db)
):
    return await create_document_requirement(db, data)


@router.get(
    "/document-requirements/{requirement_id}",
    response_model=EquipmentDocumentRequirementResponse,
)
async def read_document_requirement(requirement_id: str, db: AsyncSession = Depends(get_db)):
    requirement = await get_document_requirement(db, requirement_id)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requerimiento no encontrado")
    return requirement


@router.patch(
    "/document-requirements/{requirement_id}",
    response_model=EquipmentDocumentRequirementResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_document_requirement_endpoint(
    requirement_id: str,
    data: EquipmentDocumentRequirementUpdate,
    db: AsyncSession = Depends(get_db),
):
    requirement = await update_document_requirement(db, requirement_id, data)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requerimiento no encontrado")
    return requirement


@router.delete(
    "/document-requirements/{requirement_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_document_requirement_endpoint(
    requirement_id: str, db: AsyncSession = Depends(get_db)
):
    deleted = await delete_document_requirement(db, requirement_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Requerimiento no encontrado")
    return None


# ============================================================
# Equipment documents
# ============================================================


@router.get("/documents", response_model=EquipmentDocumentListResponse)
async def list_equipment_documents(
    equipment_id: str | None = None,
    document_type_id: str | None = None,
    skip: int = 0,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_equipment_documents(
        db,
        equipment_id=equipment_id,
        document_type_id=document_type_id,
        skip=skip,
        limit=limit,
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/documents",
    response_model=EquipmentDocumentResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_equipment_document_endpoint(
    data: EquipmentDocumentCreate, db: AsyncSession = Depends(get_db)
):
    return await create_equipment_document(db, data)


@router.get("/documents/{document_id}", response_model=EquipmentDocumentResponse)
async def read_equipment_document(document_id: str, db: AsyncSession = Depends(get_db)):
    document = await get_equipment_document(db, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return document


@router.get("/documents/{document_id}/file", response_class=Response)
async def download_equipment_document(document_id: UUID, db: AsyncSession = Depends(get_db)):
    document = await get_equipment_document(db, str(document_id))
    if not document or not document.has_managed_file:
        raise HTTPException(status_code=404, detail="No hay archivo disponible para este documento")
    try:
        content = await download_private_object(settings.supabase_document_bucket, document.storage_path)
    except (HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="No se pudo descargar el documento") from exc
    filename = quote(document.file_name or "documento", safe="")
    return Response(content, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.patch(
    "/documents/{document_id}",
    response_model=EquipmentDocumentResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_equipment_document_endpoint(
    document_id: str, data: EquipmentDocumentUpdate, db: AsyncSession = Depends(get_db)
):
    document = await update_equipment_document(db, document_id, data)
    if not document:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return document


@router.delete(
    "/documents/{document_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_equipment_document_endpoint(
    document_id: str, db: AsyncSession = Depends(get_db)
):
    return await _delete_document(db, document_id)


@router.delete("/equipment/{equipment_id}/documents/{document_id}", status_code=204,
               dependencies=[Depends(require_technician_or_higher)])
async def delete_direct_equipment_document_endpoint(
    equipment_id: str, document_id: str, db: AsyncSession = Depends(get_db),
):
    return await _delete_document(db, document_id, equipment_id)


async def _delete_document(db: AsyncSession, document_id: str, equipment_id: str | None = None):
    try:
        deleted = await delete_equipment_document(db, document_id, equipment_id=equipment_id)
    except HTTPError as exc:
        raise HTTPException(status_code=502, detail="No se pudo quitar el archivo. Inténtalo de nuevo.") from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return None


# ============================================================
# Equipment maintenance plans
# ============================================================

@router.get("/maintenance-templates", response_model=MaintenancePlanTemplateListResponse)
async def list_preventive_templates(db: AsyncSession = Depends(get_db)):
    items = await list_templates(db)
    return {"items": items, "total": len(items), "skip": 0, "limit": len(items)}


@router.get("/preventive-service-catalog")
async def preventive_service_catalog(db: AsyncSession = Depends(get_db)):
    return await list_preventive_service_catalog(db)


@router.put("/preventive-service-catalog/{service_id}/equipment-types/{equipment_type_id}",
            status_code=204, dependencies=[Depends(require_technician_or_higher)])
async def link_preventive_service_type(service_id: str, equipment_type_id: str,
                                       data: PreventiveEquipmentTypeLinkRequest | None = None,
                                       db: AsyncSession = Depends(get_db)):
    try:
        await link_preventive_equipment_type(db, service_id, equipment_type_id, data.source_plan_id if data else None)
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/maintenance-templates", response_model=MaintenancePlanTemplateResponse,
             status_code=201, dependencies=[Depends(require_technician_or_higher)])
async def create_preventive_template(data: MaintenancePlanTemplateCreate,
                                     db: AsyncSession = Depends(get_db)):
    try:
        return await save_template(db, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/maintenance-templates/{template_id}", response_model=MaintenancePlanTemplateResponse,
            dependencies=[Depends(require_technician_or_higher)])
async def replace_preventive_template(template_id: str, data: MaintenancePlanTemplateCreate,
                                      db: AsyncSession = Depends(get_db)):
    try:
        return await save_template(db, data, template_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/maintenance-plans", response_model=EquipmentMaintenancePlanListResponse)
async def list_equipment_maintenance_plans(
    equipment_id: str | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_equipment_maintenance_plans(
        db, equipment_id=equipment_id, is_active=is_active, skip=skip, limit=limit
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/maintenance-plans",
    response_model=EquipmentMaintenancePlanResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_equipment_maintenance_plan_endpoint(
    data: EquipmentMaintenancePlanCreate, db: AsyncSession = Depends(get_db)
):
    return await create_equipment_maintenance_plan(db, data)


@router.get(
    "/maintenance-plans/{plan_id}", response_model=EquipmentMaintenancePlanResponse
)
async def read_equipment_maintenance_plan(plan_id: str, db: AsyncSession = Depends(get_db)):
    plan = await get_equipment_maintenance_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan de mantenimiento no encontrado")
    return plan


@router.patch(
    "/maintenance-plans/{plan_id}",
    response_model=EquipmentMaintenancePlanResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_equipment_maintenance_plan_endpoint(
    plan_id: str,
    data: EquipmentMaintenancePlanUpdate,
    db: AsyncSession = Depends(get_db),
):
    plan = await update_equipment_maintenance_plan(db, plan_id, data)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan de mantenimiento no encontrado")
    return plan


@router.delete(
    "/maintenance-plans/{plan_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_equipment_maintenance_plan_endpoint(
    plan_id: str, db: AsyncSession = Depends(get_db)
):
    deleted = await delete_equipment_maintenance_plan(db, plan_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Plan de mantenimiento no encontrado")
    return None


# ============================================================
# Service orders
# ============================================================


@router.get("/service-orders", response_model=ServiceOrderListResponse)
async def list_service_orders(
    equipment_id: str | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_service_orders(
        db, equipment_id=equipment_id, status=status, skip=skip, limit=limit
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/service-orders",
    response_model=ServiceOrderResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_service_order_endpoint(
    data: ServiceOrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        return await create_service_order(db, data, created_by=current_user.staff_profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/service-orders/{order_id}", response_model=ServiceOrderResponse)
async def read_service_order(order_id: str, db: AsyncSession = Depends(get_db)):
    order = await get_service_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")
    return order


@router.get(
    "/service-orders/{order_id}/phases",
    response_model=ServiceOrderPhaseListResponse,
)
async def read_service_order_phases(order_id: str, db: AsyncSession = Depends(get_db)):
    if not await get_service_order(db, order_id):
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")
    items = await list_order_phases(db, order_id)
    return {"items": items, "total": len(items)}


@router.post(
    "/service-orders/{order_id}/phases",
    response_model=ServiceOrderPhaseResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_service_order_phase(
    order_id: str,
    data: ServiceOrderPhaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        return await start_order_phase(
            db, order_id, data.name, data.notes, current_user.staff_profile_id,
            expected_current_phase_id=data.expected_current_phase_id,
        )
    except ValueError as exc:
        status_code = 404 if str(exc) == "Orden de servicio no encontrada" else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.post(
    "/service-orders/{order_id}/phases/{phase_id}/finish",
    response_model=ServiceOrderPhaseResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def finish_service_order_phase_endpoint(
    order_id: str, phase_id: str, db: AsyncSession = Depends(get_db)
):
    try:
        return await finish_order_phase(db, order_id, phase_id)
    except ValueError as exc:
        status_code = 404 if "no encontrada" in str(exc) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.patch(
    "/service-orders/{order_id}/phases/{phase_id}",
    response_model=ServiceOrderPhaseResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_service_order_phase_endpoint(
    order_id: str,
    phase_id: str,
    data: ServiceOrderPhaseUpdate,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await update_order_phase(db, order_id, phase_id, data.name, data.notes)
    except ValueError as exc:
        status_code = 404 if "no encontrada" in str(exc) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.put(
    "/service-orders/{order_id}/service-report",
    response_model=ServiceOrderResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_order_service_report(
    order_id: str, data: ServiceReport, db: AsyncSession = Depends(get_db)
):
    try:
        return await save_service_report(db, order_id, data)
    except ValueError as exc:
        status_code = 404 if str(exc) == "Orden de servicio no encontrada" else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.patch(
    "/service-orders/{order_id}",
    response_model=ServiceOrderResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_service_order_endpoint(
    order_id: str, data: ServiceOrderUpdate, db: AsyncSession = Depends(get_db)
):
    try:
        order = await update_service_order(db, order_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not order:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")
    return order


@router.post(
    "/service-orders/{order_id}/close",
    response_model=ServiceOrderResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def close_service_order_endpoint(
    order_id: str,
    data: ServiceOrderClose,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    order = await get_service_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")

    try:
        order = await close_service_order(
            db, order_id, data, closed_by=current_user.staff_profile_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return order


@router.post(
    "/service-orders/{order_id}/start",
    response_model=ServiceOrderResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def start_service_order_endpoint(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    order = await get_service_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")

    try:
        order = await start_service_order(
            db, order_id, started_by=current_user.staff_profile_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return order


@router.get(
    "/service-orders/{order_id}/documents",
    response_model=EquipmentDocumentListResponse,
)
async def list_service_order_documents(
    order_id: str, db: AsyncSession = Depends(get_db)
):
    order = await get_service_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")

    items = await get_equipment_documents_by_service_order(db, order_id)
    return {"items": items, "total": len(items), "skip": 0, "limit": len(items)}


@router.post("/service-orders/{order_id}/documents", response_model=EquipmentDocumentResponse,
             status_code=201, dependencies=[Depends(require_technician_or_higher)])
async def upload_service_order_document(
    order_id: str,
    file: UploadFile = File(...),
    upload_id: UUID = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    filename, content = await _read_document_upload(file)
    try:
        return await create_service_order_document(
            db, order_id, upload_id, filename, content, current_user.staff_profile_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except HTTPError as exc:
        raise HTTPException(status_code=502, detail="No se pudo guardar el archivo. Inténtalo de nuevo.") from exc


@router.post("/equipment/{equipment_id}/documents", response_model=EquipmentDocumentResponse,
             status_code=201, dependencies=[Depends(require_technician_or_higher)])
async def upload_direct_equipment_document(
    equipment_id: str,
    file: UploadFile = File(...),
    upload_id: UUID = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    filename, content = await _read_document_upload(file)
    try:
        return await create_direct_equipment_document(
            db, equipment_id, upload_id, filename, content, current_user.staff_profile_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except HTTPError as exc:
        raise HTTPException(status_code=502, detail="No se pudo guardar el archivo. Inténtalo de nuevo.") from exc


async def _read_document_upload(file: UploadFile) -> tuple[str, bytes]:
    filename = PurePosixPath((file.filename or "").replace("\\", "/")).name
    if (not filename or len(filename) > 255 or not filename.isprintable()
            or PurePosixPath(filename).suffix.lower() not in DOCUMENT_EXTENSIONS):
        raise HTTPException(status_code=415, detail="Selecciona un archivo de un formato admitido")
    content = await file.read(MAX_ATTACHMENT_BYTES + 1)
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(status_code=413, detail="El archivo supera el límite de 15 MB")
    if not content:
        raise HTTPException(status_code=400, detail="Selecciona un archivo que no esté vacío")
    return filename, content


@router.delete(
    "/service-orders/{order_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_service_order_endpoint(order_id: str, db: AsyncSession = Depends(get_db)):
    try:
        deleted = await delete_service_order(db, order_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Orden de servicio no encontrada")
    return None


# ============================================================
# Service order tasks
# ============================================================


@router.post(
    "/service-orders/{order_id}/tasks",
    response_model=ServiceOrderTaskResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_service_order_task_endpoint(
    order_id: str, data: ServiceOrderTaskCreate, db: AsyncSession = Depends(get_db)
):
    try:
        return await create_service_order_task(db, order_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/service-order-tasks/{task_id}", response_model=ServiceOrderTaskResponse)
async def read_service_order_task(task_id: str, db: AsyncSession = Depends(get_db)):
    task = await get_service_order_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return task


@router.patch(
    "/service-order-tasks/{task_id}",
    response_model=ServiceOrderTaskResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_service_order_task_endpoint(
    task_id: str, data: ServiceOrderTaskUpdate, db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        task = await update_service_order_task(
            db, task_id, data, changed_by=current_user.staff_profile_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not task:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return task


@router.delete(
    "/service-order-tasks/{task_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_service_order_task_endpoint(
    task_id: str, db: AsyncSession = Depends(get_db)
):
    try:
        deleted = await delete_service_order_task(db, task_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Tarea no encontrada")
    return None


# ============================================================
# Calibrations
# ============================================================


@router.get("/calibrations", response_model=CalibrationListResponse)
async def list_calibrations(
    equipment_id: str | None = None,
    result: str | None = None,
    skip: int = 0,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_calibrations(
        db, equipment_id=equipment_id, result=result, skip=skip, limit=limit
    )
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.post(
    "/calibrations",
    response_model=CalibrationResponse,
    status_code=201,
    dependencies=[Depends(require_technician_or_higher)],
)
async def create_calibration_endpoint(
    data: CalibrationCreate, db: AsyncSession = Depends(get_db)
):
    return await create_calibration(db, data)


@router.get("/calibrations/{calibration_id}", response_model=CalibrationResponse)
async def read_calibration(calibration_id: str, db: AsyncSession = Depends(get_db)):
    calibration = await get_calibration(db, calibration_id)
    if not calibration:
        raise HTTPException(status_code=404, detail="Calibracion no encontrada")
    return calibration


@router.patch(
    "/calibrations/{calibration_id}",
    response_model=CalibrationResponse,
    dependencies=[Depends(require_technician_or_higher)],
)
async def update_calibration_endpoint(
    calibration_id: str, data: CalibrationUpdate, db: AsyncSession = Depends(get_db)
):
    calibration = await update_calibration(db, calibration_id, data)
    if not calibration:
        raise HTTPException(status_code=404, detail="Calibracion no encontrada")
    return calibration


@router.delete(
    "/calibrations/{calibration_id}",
    status_code=204,
    dependencies=[Depends(require_technician_or_higher)],
)
async def delete_calibration_endpoint(
    calibration_id: str, db: AsyncSession = Depends(get_db)
):
    deleted = await delete_calibration(db, calibration_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Calibracion no encontrada")
    return None


# ============================================================
# Equipment status history
# ============================================================


@router.get(
    "/equipment/{equipment_id}/status-history",
    response_model=EquipmentStatusHistoryListResponse,
)
async def list_equipment_status_history(
    equipment_id: str,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items = await get_equipment_status_history(db, equipment_id, limit=limit)
    return {"items": items, "total": len(items)}


@router.get(
    "/equipment/{equipment_id}/downtime-history",
    response_model=EquipmentStatusHistoryListResponse,
)
async def list_equipment_downtime_history(
    equipment_id: str,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
):
    items = await get_downtime_history(db, equipment_id, limit=limit)
    return {"items": items, "total": len(items)}


@router.get(
    "/equipment/{equipment_id}/current-downtime",
    response_model=EquipmentStatusHistoryListResponse,
)
async def get_equipment_current_downtime(
    equipment_id: str, db: AsyncSession = Depends(get_db)
):
    item = await get_current_downtime_event(db, equipment_id)
    return {"items": [item] if item else [], "total": 1 if item else 0}
