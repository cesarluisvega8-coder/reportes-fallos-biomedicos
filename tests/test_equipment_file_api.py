import uuid
from datetime import date

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db
from models.equipment import Equipment
from schemas.equipment import EquipmentCreate
from schemas.equipment_document import (
    EquipmentDocumentCreate,
    EquipmentDocumentRequirementCreate,
    EquipmentDocumentTypeCreate,
)
from schemas.maintenance_plan import (
    EquipmentMaintenancePlanCreate,
    MaintenancePlanTemplateCreate,
)
from schemas.service_order import ServiceOrderCreate, ServiceOrderTaskCreate
from schemas.calibration import CalibrationCreate
from schemas.ticket import TicketCreate
from services.equipment_crud_service import create_equipment
from services.ticket_service import create_ticket


def _auth_client(db, role: str):
    """Factory de clientes HTTP autenticados con un rol especifico."""

    async def _override_get_db():
        yield db

    async def _override_get_current_user():
        yield CurrentUser(
            auth_user_id=uuid.uuid4(),
            role=role,
            full_name=f"Test {role.title()}",
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_get_current_user
    return ASGITransport(app=app)


@pytest_asyncio.fixture
async def client(db):
    """Cliente HTTP autenticado como tecnico."""
    transport = _auth_client(db, "technician")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_client(db):
    """Cliente HTTP autenticado como administrador."""
    transport = _auth_client(db, "admin")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not pytest.importorskip("os").getenv("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL no esta configurada; omitiendo tests de integracion",
    ),
]


async def _clean_equipment_file_data(db):
    """Limpia unicamente los registros creados por estos tests."""
    await db.execute(
        text("DELETE FROM calibrations WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM service_order_tasks WHERE service_order_id IN ("
             "SELECT so.id FROM service_orders so JOIN equipment e ON e.id = so.equipment_id "
             "WHERE e.internal_code LIKE 'FILE-%' OR e.public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM equipment_documents WHERE service_order_id IN ("
             "SELECT so.id FROM service_orders so JOIN equipment e ON e.id = so.equipment_id "
             "WHERE e.internal_code LIKE 'FILE-%' OR e.public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM service_orders WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM ticket_attachments WHERE ticket_id IN ("
             "SELECT t.id FROM tickets t JOIN equipment e ON e.id = t.equipment_id "
             "WHERE e.internal_code LIKE 'FILE-%' OR e.public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM tickets WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM equipment_maintenance_plans WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM equipment_documents WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM equipment_document_requirements WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(
        text("DELETE FROM equipment_assignments WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%')")
    )
    await db.execute(text("DELETE FROM equipment WHERE internal_code LIKE 'FILE-%' OR public_identifier LIKE 'EQ-FILE-%'"))
    await db.execute(text("DELETE FROM maintenance_plan_templates WHERE name LIKE 'TMPL-FILE-%'"))
    await db.execute(text("DELETE FROM equipment_document_types WHERE name LIKE 'TYPE-FILE-%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'FILE-%'"))
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'FILE-%'"))
    await db.execute(text("DELETE FROM equipment_types WHERE prefix LIKE 'FILE%'"))
    await db.execute(text("DELETE FROM headquarters WHERE name LIKE 'FILE-%'"))
    await db.commit()


async def _seed_catalogs(db):
    """Crea sede, servicio, ubicacion y tipo de equipo para los tests."""
    headquarter_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_type_id = str(uuid.uuid4())

    await db.execute(
        text("INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'FILE-Headquarter', TRUE)"),
        {"id": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'FILE-Service', :hq, TRUE)"),
        {"id": service_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'FILE-Location', :hq, TRUE)"),
        {"id": location_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'FILE-Ventilador', 'FILE', 1, TRUE)"),
        {"id": equipment_type_id},
    )
    await db.commit()

    return headquarter_id, service_id, location_id, equipment_type_id


async def _seed_equipment_and_template(db):
    headquarter_id, service_id, location_id, equipment_type_id = await _seed_catalogs(db)
    equipment = await create_equipment(
        db,
        EquipmentCreate(
            name="Ventilador de ficha",
            equipment_type_id=equipment_type_id,
            headquarter_id=headquarter_id,
            service_id=service_id,
            location_id=location_id,
            criticality="alta",
            operational_status="operativo",
            ownership="propio",
            manufacturer="Drager",
        ),
    )

    template_id = str(uuid.uuid4())
    await db.execute(
        text(
            "INSERT INTO maintenance_plan_templates (id, name, description, default_frequency_months, is_active) "
            "VALUES (:id, 'TMPL-FILE-Mensual', 'Revision mensual', 1, TRUE)"
        ),
        {"id": template_id},
    )
    await db.commit()

    return equipment.id, template_id


async def test_document_type_crud(admin_client, db):
    await _clean_equipment_file_data(db)

    # Crear
    response = await admin_client.post(
        "/api/equipment-file/document-types",
        json={"name": "TYPE-FILE-Manual", "description": "Manual del equipo", "requires_attachment": True},
    )
    assert response.status_code == 201
    doc_type = response.json()
    assert doc_type["name"] == "TYPE-FILE-Manual"

    # Listar
    response = await admin_client.get("/api/equipment-file/document-types")
    assert response.status_code == 200
    data = response.json()
    assert any(dt["id"] == doc_type["id"] for dt in data["items"])

    # Detalle
    response = await admin_client.get(f"/api/equipment-file/document-types/{doc_type['id']}")
    assert response.status_code == 200
    assert response.json()["name"] == "TYPE-FILE-Manual"

    # Actualizar
    response = await admin_client.patch(
        f"/api/equipment-file/document-types/{doc_type['id']}",
        json={"requires_validity": True},
    )
    assert response.status_code == 200
    assert response.json()["requires_validity"] is True


async def test_document_requirement_and_document_crud(client, admin_client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    # Crear tipo de documento (requiere admin)
    response = await admin_client.post(
        "/api/equipment-file/document-types",
        json={"name": "TYPE-FILE-Certificado", "requires_validity": True},
    )
    doc_type_id = response.json()["id"]

    # Crear requerimiento
    response = await client.post(
        "/api/equipment-file/document-requirements",
        json={"equipment_id": equipment_id, "document_type_id": doc_type_id, "applicability": "required"},
    )
    assert response.status_code == 201
    requirement = response.json()
    assert requirement["equipment_id"] == equipment_id
    assert requirement["document_type"]["id"] == doc_type_id

    # Listar requerimientos del equipo
    response = await client.get(f"/api/equipment-file/equipment/{equipment_id}/document-requirements")
    assert response.status_code == 200
    data = response.json()
    assert any(r["id"] == requirement["id"] for r in data["items"])

    # Crear documento
    response = await client.post(
        "/api/equipment-file/documents",
        json={
            "equipment_id": equipment_id,
            "document_type_id": doc_type_id,
            "title": "Certificado 2026",
            "storage_path": "https://example.com/cert.pdf",
            "expiry_date": "2027-01-01",
        },
    )
    assert response.status_code == 201
    document = response.json()
    assert document["equipment"]["id"] == equipment_id
    assert document["document_type"]["id"] == doc_type_id

    # Listar documentos del equipo
    response = await client.get(f"/api/equipment-file/documents?equipment_id={equipment_id}")
    assert response.status_code == 200
    data = response.json()
    assert any(d["id"] == document["id"] for d in data["items"])

    # Actualizar documento
    response = await client.patch(
        f"/api/equipment-file/documents/{document['id']}",
        json={"version": "v2"},
    )
    assert response.status_code == 200
    assert response.json()["version"] == "v2"

    # Eliminar documento
    response = await client.delete(f"/api/equipment-file/documents/{document['id']}")
    assert response.status_code == 204


async def test_equipment_maintenance_plan_crud(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, template_id = await _seed_equipment_and_template(db)

    response = await client.post(
        "/api/equipment-file/maintenance-plans",
        json={
            "equipment_id": equipment_id,
            "plan_template_id": template_id,
            "start_date": "2026-01-01",
            "next_due_date": "2026-02-01",
            "custom_frequency_months": 1,
        },
    )
    assert response.status_code == 201
    plan = response.json()
    assert plan["equipment"]["id"] == equipment_id
    assert plan["plan_template"]["id"] == template_id

    response = await client.get(f"/api/equipment-file/maintenance-plans?equipment_id={equipment_id}")
    assert response.status_code == 200
    data = response.json()
    assert any(p["id"] == plan["id"] for p in data["items"])

    response = await client.patch(
        f"/api/equipment-file/maintenance-plans/{plan['id']}",
        json={"notes": "Nota actualizada"},
    )
    assert response.status_code == 200
    assert response.json()["notes"] == "Nota actualizada"

    response = await client.delete(f"/api/equipment-file/maintenance-plans/{plan['id']}")
    assert response.status_code == 204


async def test_service_order_crud(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    ticket = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            description="Fallo para CRUD de orden",
            clinical_impact=3,
            status="EN_PROGRESO",
        ),
    )

    response = await client.post(
        "/api/equipment-file/service-orders",
        json={
            "equipment_id": equipment_id,
            "order_type": "corrective",
            "ticket_id": ticket.id,
            "status": "pending",
            "tasks": [{"description": "Revisar modulo de presion", "order_index": 1}],
        },
    )
    assert response.status_code == 201
    order = response.json()
    assert order["order_number"].startswith("OS-")
    assert order["equipment"]["id"] == equipment_id
    assert order["ticket_id"] == ticket.id
    assert len(order["tasks"]) == 1

    response = await client.get(f"/api/equipment-file/service-orders?equipment_id={equipment_id}")
    assert response.status_code == 200
    data = response.json()
    assert any(o["id"] == order["id"] for o in data["items"])

    # Agregar tarea
    response = await client.post(
        f"/api/equipment-file/service-orders/{order['id']}/tasks",
        json={"description": "Cambiar filtro", "order_index": 2},
    )
    assert response.status_code == 201
    task = response.json()

    # Completar tarea
    response = await client.patch(
        f"/api/equipment-file/service-order-tasks/{task['id']}",
        json={"is_completed": True},
    )
    assert response.status_code == 200
    assert response.json()["is_completed"] is True
    assert response.json()["completed_at"] is not None

    # Actualizar orden
    response = await client.patch(
        f"/api/equipment-file/service-orders/{order['id']}",
        json={"status": "completed", "downtime_hours": 2.5},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "completed"

    response = await client.delete(f"/api/equipment-file/service-orders/{order['id']}")
    assert response.status_code == 204


async def test_service_order_close(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    ticket = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            description="Fallo para cierre de orden",
            clinical_impact=3,
            status="EN_PROGRESO",
        ),
    )

    response = await client.post(
        "/api/equipment-file/service-orders",
        json={
            "equipment_id": equipment_id,
            "order_type": "corrective",
            "ticket_id": ticket.id,
            "status": "in_progress",
        },
    )
    assert response.status_code == 201
    order = response.json()

    report = await client.put(
        f"/api/equipment-file/service-orders/{order['id']}/service-report",
        json={"procedure": "Se cambió módulo", "final_status": "working"},
    )
    assert report.status_code == 200

    response = await client.post(
        f"/api/equipment-file/service-orders/{order['id']}/close",
        json={
            "result_notes": "Reparacion completada; se cambio modulo",
            "downtime_hours": 3.5,
            "close_ticket": False,
        },
    )
    assert response.status_code == 200
    closed = response.json()
    assert closed["status"] == "completed"
    assert closed["result_notes"] == "Reparacion completada; se cambio modulo"
    assert closed["downtime_hours"] == 3.5
    assert closed["completed_at"] is not None


async def test_service_order_close_closes_linked_ticket(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    ticket = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            description="Fallo para cierre desde orden",
            clinical_impact=4,
            status="EN_PROGRESO",
        ),
    )

    response = await client.post(
        "/api/equipment-file/service-orders",
        json={
            "equipment_id": equipment_id,
            "order_type": "corrective",
            "ticket_id": ticket.id,
            "status": "in_progress",
        },
    )
    assert response.status_code == 201
    order = response.json()

    report = await client.put(
        f"/api/equipment-file/service-orders/{order['id']}/service-report",
        json={"procedure": "Se atendió la falla", "final_status": "working"},
    )
    assert report.status_code == 200

    response = await client.post(
        f"/api/equipment-file/service-orders/{order['id']}/close",
        json={
            "result_notes": "Ticket cerrado junto con la orden",
            "close_ticket": True,
        },
    )
    assert response.status_code == 200
    closed_order = response.json()
    assert closed_order["status"] == "completed"
    response = await client.get(f"/api/tickets/{ticket.id}")
    assert response.status_code == 200
    closed_ticket = response.json()
    assert closed_ticket["status"] == "CERRADO"
    assert closed_ticket["closed_at"] is not None
    assert closed_ticket["response_time_hours"] is not None


async def test_service_order_phase_history_survives_closure(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)
    ticket = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            description="Instalación de accesorio para fases",
            clinical_impact=2,
            report_type="installation",
        ),
    )
    created = await client.post(
        "/api/equipment-file/service-orders",
        json={
            "equipment_id": equipment_id,
            "order_type": "installation",
            "ticket_id": ticket.id,
            "status": "in_progress",
        },
    )
    assert created.status_code == 201
    order_id = created.json()["id"]

    first = await client.post(
        f"/api/equipment-file/service-orders/{order_id}/phases",
        json={"name": "En diagnóstico"},
    )
    assert first.status_code == 201
    second = await client.post(
        f"/api/equipment-file/service-orders/{order_id}/phases",
        json={"name": "En intervención", "notes": "Cambio de accesorio"},
    )
    assert second.status_code == 201
    history = await client.get(f"/api/equipment-file/service-orders/{order_id}/phases")
    assert history.status_code == 200
    assert history.json()["total"] == 2
    assert history.json()["items"][0]["ended_at"] is not None
    assert history.json()["items"][1]["ended_at"] is None

    report = await client.put(
        f"/api/equipment-file/service-orders/{order_id}/service-report",
        json={"procedure": "Se instaló accesorio", "final_status": "working"},
    )
    assert report.status_code == 200
    closed = await client.post(
        f"/api/equipment-file/service-orders/{order_id}/close",
        json={"close_ticket": False},
    )
    assert closed.status_code == 200
    history = await client.get(f"/api/equipment-file/service-orders/{order_id}/phases")
    assert all(phase["ended_at"] is not None for phase in history.json()["items"])

    rejected = await client.post(
        f"/api/equipment-file/service-orders/{order_id}/phases",
        json={"name": "Nueva fase"},
    )
    assert rejected.status_code == 400


async def test_service_order_documents_as_evidence(client, admin_client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    ticket = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            description="Fallo para evidencia de orden",
            clinical_impact=3,
            status="EN_PROGRESO",
        ),
    )

    response = await admin_client.post(
        "/api/equipment-file/document-types",
        json={"name": "TYPE-FILE-Evidencia", "requires_attachment": True},
    )
    doc_type_id = response.json()["id"]

    response = await client.post(
        "/api/equipment-file/service-orders",
        json={
            "equipment_id": equipment_id,
            "order_type": "corrective",
            "ticket_id": ticket.id,
            "status": "in_progress",
        },
    )
    assert response.status_code == 201
    order = response.json()

    response = await client.post(
        "/api/equipment-file/documents",
        json={
            "equipment_id": equipment_id,
            "document_type_id": doc_type_id,
            "title": "Foto evidencia",
            "storage_path": "https://example.com/evidence.jpg",
            "service_order_id": order["id"],
        },
    )
    assert response.status_code == 201
    document = response.json()
    assert document["service_order_id"] == order["id"]

    response = await client.get(f"/api/equipment-file/service-orders/{order['id']}/documents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == document["id"]


async def test_calibration_crud(client, db):
    await _clean_equipment_file_data(db)
    equipment_id, _ = await _seed_equipment_and_template(db)

    response = await client.post(
        "/api/equipment-file/calibrations",
        json={
            "equipment_id": equipment_id,
            "calibration_date": "2026-06-01",
            "next_calibration_date": "2027-06-01",
            "performed_by": "Empresa Calibraciones SAS",
            "is_external": True,
            "result": "approved",
            "measurements": {"presion": 101.3, "flujo": 15.2},
        },
    )
    assert response.status_code == 201
    calibration = response.json()
    assert calibration["equipment"]["id"] == equipment_id
    assert calibration["result"] == "approved"
    assert calibration["measurements"]["presion"] == 101.3

    response = await client.get(f"/api/equipment-file/calibrations?equipment_id={equipment_id}")
    assert response.status_code == 200
    data = response.json()
    assert any(c["id"] == calibration["id"] for c in data["items"])

    response = await client.patch(
        f"/api/equipment-file/calibrations/{calibration['id']}",
        json={"result": "rejected", "result_notes": "Fuera de tolerancia"},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "rejected"

    response = await client.delete(f"/api/equipment-file/calibrations/{calibration['id']}")
    assert response.status_code == 204
