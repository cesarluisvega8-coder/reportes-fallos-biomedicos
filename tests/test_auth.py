import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db


async def _seed_auth_catalogs(db):
    """Crea sede, servicio, ubicacion y tipo de equipo para los tests de auth."""
    headquarter_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_type_id = str(uuid.uuid4())

    await db.execute(
        text("INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'AUTH-Headquarter', TRUE)"),
        {"id": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'AUTH-Service', :hq, TRUE)"),
        {"id": service_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'AUTH-Location', :hq, TRUE)"),
        {"id": location_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'AUTH-Monitor', 'AUTH', 1, TRUE)"),
        {"id": equipment_type_id},
    )
    await db.commit()
    return headquarter_id, service_id, location_id, equipment_type_id


async def _clean_auth_test_data(db):
    """Limpia registros creados por los tests de autenticacion."""
    await db.execute(
        text("DELETE FROM equipment_assignments WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'AUTH-%' OR public_identifier LIKE 'EQ-AUTH-%')")
    )
    await db.execute(text("DELETE FROM equipment WHERE internal_code LIKE 'AUTH-%' OR public_identifier LIKE 'EQ-AUTH-%'"))
    await db.execute(text("DELETE FROM equipment_document_types WHERE name LIKE 'TYPE-AUTH-%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'AUTH-%'"))
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'AUTH-%'"))
    await db.execute(text("DELETE FROM equipment_types WHERE prefix LIKE 'AUTH%'"))
    await db.execute(text("DELETE FROM headquarters WHERE name LIKE 'AUTH-%'"))
    await db.commit()


@pytest_asyncio.fixture
async def anonymous_client(db):
    """Cliente HTTP sin autenticacion."""

    async def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides.pop(get_current_user, None)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


def _role_client(db, role: str):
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
async def viewer_client(db):
    transport = _role_client(db, "viewer")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def technician_client(db):
    transport = _role_client(db, "technician")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_client(db):
    transport = _role_client(db, "admin")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def auth_catalogs(db):
    await _clean_auth_test_data(db)
    return await _seed_auth_catalogs(db)


pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not pytest.importorskip("os").getenv("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL no esta configurada; omitiendo tests de integracion",
    ),
]


async def test_anonymous_request_to_protected_endpoint_fails(anonymous_client):
    response = await anonymous_client.get("/api/dashboard/summary")
    assert response.status_code == 401


async def test_viewer_can_read_dashboard(viewer_client):
    response = await viewer_client.get("/api/dashboard/summary")
    assert response.status_code == 200


async def test_viewer_can_read_equipment(viewer_client):
    response = await viewer_client.get("/api/equipment/")
    assert response.status_code == 200


async def test_viewer_cannot_create_equipment(viewer_client, auth_catalogs):
    headquarter_id, service_id, location_id, equipment_type_id = auth_catalogs
    response = await viewer_client.post(
        "/api/equipment/",
        json={
            "name": "Equipo auth test",
            "equipment_type_id": equipment_type_id,
            "headquarter_id": headquarter_id,
            "service_id": service_id,
            "location_id": location_id,
            "criticality": "media",
            "operational_status": "operativo",
            "ownership": "propio",
        },
    )
    assert response.status_code == 403


async def test_technician_can_create_equipment(technician_client, db, auth_catalogs):
    headquarter_id, service_id, location_id, equipment_type_id = auth_catalogs
    response = await technician_client.post(
        "/api/equipment/",
        json={
            "name": "Equipo auth test",
            "equipment_type_id": equipment_type_id,
            "headquarter_id": headquarter_id,
            "service_id": service_id,
            "location_id": location_id,
            "criticality": "media",
            "operational_status": "operativo",
            "ownership": "propio",
        },
    )
    assert response.status_code == 201


async def test_technician_cannot_create_document_type(technician_client):
    response = await technician_client.post(
        "/api/equipment-file/document-types",
        json={"name": "TYPE-AUTH-Test", "requires_attachment": True},
    )
    assert response.status_code == 403


async def test_admin_can_create_document_type(admin_client, db):
    await _clean_auth_test_data(db)
    response = await admin_client.post(
        "/api/equipment-file/document-types",
        json={"name": "TYPE-AUTH-Admin", "requires_attachment": True},
    )
    assert response.status_code == 201
