import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db
from models.equipment import Equipment
from schemas.equipment import EquipmentCreate
from services.equipment_crud_service import create_equipment


@pytest_asyncio.fixture
async def client(db):
    """Cliente HTTP autenticado que usa la misma sesion de base de datos del test."""

    async def _override_get_db():
        yield db

    async def _override_get_current_user():
        yield CurrentUser(
            auth_user_id=uuid.uuid4(),
            role="technician",
            full_name="Test Technician",
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_get_current_user
    transport = ASGITransport(app=app)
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


async def _clean_equipment_test_data(db):
    """Limpia unicamente los registros creados por estos tests."""
    await db.execute(
        text("DELETE FROM equipment_assignments WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'CRUD-%' OR public_identifier LIKE 'EQ-CRUD-%')")
    )
    await db.execute(text("DELETE FROM equipment WHERE internal_code LIKE 'CRUD-%' OR public_identifier LIKE 'EQ-CRUD-%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'CRUD-%'"))
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'CRUD-%'"))
    await db.execute(text("DELETE FROM equipment_types WHERE prefix LIKE 'CRUD%'"))
    await db.execute(text("DELETE FROM headquarters WHERE name LIKE 'CRUD-%'"))
    await db.commit()


async def _seed_catalogs(db):
    """Crea sede, servicio, ubicacion y tipo de equipo para los tests."""
    headquarter_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_type_id = str(uuid.uuid4())

    await db.execute(
        text("INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'CRUD-Headquarter', TRUE)"),
        {"id": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'CRUD-Service', :hq, TRUE)"),
        {"id": service_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'CRUD-Location', :hq, TRUE)"),
        {"id": location_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'CRUD-Monitor', 'CRUD', 1, TRUE)"),
        {"id": equipment_type_id},
    )
    await db.commit()

    return headquarter_id, service_id, location_id, equipment_type_id


async def _seed_equipment(db):
    _, service_id, location_id, equipment_type_id = await _seed_catalogs(db)

    eq1 = await create_equipment(
        db,
        EquipmentCreate(
            name="Monitor multiparametrico",
            equipment_type_id=equipment_type_id,
            headquarter_id=(await db.execute(text("SELECT id FROM headquarters WHERE name = 'CRUD-Headquarter'"))).scalar_one(),
            service_id=service_id,
            location_id=location_id,
            criticality="media",
            operational_status="operativo",
            ownership="propio",
            manufacturer="Philips",
            model="MX450",
        ),
    )
    eq2 = await create_equipment(
        db,
        EquipmentCreate(
            name="Bomba de infusion",
            equipment_type_id=equipment_type_id,
            headquarter_id=(await db.execute(text("SELECT id FROM headquarters WHERE name = 'CRUD-Headquarter'"))).scalar_one(),
            service_id=service_id,
            location_id=location_id,
            criticality="alta",
            operational_status="fuera_de_servicio",
            ownership="propio",
            manufacturer="B Braun",
            is_active=False,
        ),
    )
    return eq1, eq2


async def test_list_equipment_paginated_and_filtered(client, db):
    await _clean_equipment_test_data(db)
    eq1, eq2 = await _seed_equipment(db)

    response = await client.get("/api/equipment/?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2

    response = await client.get("/api/equipment/?search=monitor")
    assert response.status_code == 200
    data = response.json()
    assert all("monitor" in (eq["name"] or "").lower() for eq in data["items"])

    response = await client.get("/api/equipment/?is_active=false")
    assert response.status_code == 200
    data = response.json()
    assert all(eq["is_active"] is False for eq in data["items"])
    assert any(eq["id"] == eq2.id for eq in data["items"])


async def test_create_equipment(client, db):
    await _clean_equipment_test_data(db)
    headquarter_id, service_id, location_id, equipment_type_id = await _seed_catalogs(db)

    payload = {
        "name": "Desfibrilador",
        "equipment_type_id": equipment_type_id,
        "headquarter_id": headquarter_id,
        "service_id": service_id,
        "location_name": "Urgencias, cubículo 2",
        "criticality": "alta",
        "operational_status": "operativo",
        "ownership": "propio",
        "manufacturer": "Zoll",
    }
    response = await client.post("/api/equipment/", json=payload)
    assert response.status_code == 201
    equipment = response.json()
    assert equipment["internal_code"].startswith("CRUD-")
    assert equipment["public_identifier"].startswith("EQ-")
    assert equipment["name"] == "Desfibrilador"
    assert equipment["is_active"] is True
    assert equipment["location_name"] == "Urgencias, cubículo 2"
    catalog_location = await db.execute(
        text("SELECT COUNT(*) FROM locations WHERE name = 'Urgencias, cubículo 2'")
    )
    assert catalog_location.scalar_one() == 0


async def test_create_equipment_validates_relationships(client, db):
    await _clean_equipment_test_data(db)
    headquarter_id, service_id, location_id, equipment_type_id = await _seed_catalogs(db)

    # Servicio que no pertenece a la sede
    other_hq = str(uuid.uuid4())
    await db.execute(
        text("INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'CRUD-Other', TRUE)"),
        {"id": other_hq},
    )
    await db.commit()

    payload = {
        "name": "Equipo mala sede",
        "equipment_type_id": equipment_type_id,
        "headquarter_id": other_hq,
        "service_id": service_id,
        "location_id": location_id,
        "criticality": "media",
        "operational_status": "operativo",
        "ownership": "propio",
    }
    response = await client.post("/api/equipment/", json=payload)
    assert response.status_code == 400


async def test_get_equipment_detail(client, db):
    await _clean_equipment_test_data(db)
    eq1, _ = await _seed_equipment(db)

    response = await client.get(f"/api/equipment/{eq1.id}")
    assert response.status_code == 200
    equipment = response.json()
    assert equipment["id"] == eq1.id
    assert equipment["name"] == "Monitor multiparametrico"
    assert equipment["service"]["name"] == "CRUD-Service"


async def test_get_equipment_not_found(client, db):
    await _clean_equipment_test_data(db)

    response = await client.get(f"/api/equipment/{uuid.uuid4()}")
    assert response.status_code == 404


async def test_update_equipment(client, db):
    await _clean_equipment_test_data(db)
    eq1, _ = await _seed_equipment(db)

    response = await client.patch(
        f"/api/equipment/{eq1.id}",
        json={"operational_status": "fuera_de_servicio", "model": "MX550"},
    )
    assert response.status_code == 200
    equipment = response.json()
    assert equipment["operational_status"] == "fuera_de_servicio"
    assert equipment["model"] == "MX550"
    assert equipment["manufacturer"] == "Philips"
