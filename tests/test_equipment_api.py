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
             "SELECT id FROM equipment WHERE public_identifier LIKE 'EQ-CRUD-%')")
    )
    await db.execute(text("DELETE FROM equipment WHERE public_identifier LIKE 'EQ-CRUD-%'"))
    await db.commit()


async def _seed_equipment(db):
    eq1 = await create_equipment(
        db,
        EquipmentCreate(
            internal_code="INT-CRUD-001",
            public_identifier="EQ-CRUD-001",
            name="Monitor multiparametrico",
            equipment_type="Monitor",
            manufacturer="Philips",
            model="MX450",
        ),
    )
    eq2 = await create_equipment(
        db,
        EquipmentCreate(
            internal_code="INT-CRUD-002",
            public_identifier="EQ-CRUD-002",
            name="Bomba de infusion",
            equipment_type="Bomba",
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

    payload = {
        "internal_code": "INT-CRUD-003",
        "public_identifier": "EQ-CRUD-003",
        "name": "Desfibrilador",
        "manufacturer": "Zoll",
    }
    response = await client.post("/api/equipment/", json=payload)
    assert response.status_code == 201
    equipment = response.json()
    assert equipment["internal_code"] == "INT-CRUD-003"
    assert equipment["public_identifier"] == "EQ-CRUD-003"
    assert equipment["name"] == "Desfibrilador"
    assert equipment["is_active"] is True


async def test_create_equipment_duplicate_public_identifier(client, db):
    await _clean_equipment_test_data(db)
    await _seed_equipment(db)

    payload = {
        "internal_code": "INT-CRUD-DUP",
        "public_identifier": "EQ-CRUD-001",
        "name": "Duplicado",
    }
    response = await client.post("/api/equipment/", json=payload)
    assert response.status_code == 409


async def test_get_equipment_detail(client, db):
    await _clean_equipment_test_data(db)
    eq1, _ = await _seed_equipment(db)

    response = await client.get(f"/api/equipment/{eq1.id}")
    assert response.status_code == 200
    equipment = response.json()
    assert equipment["id"] == eq1.id
    assert equipment["name"] == "Monitor multiparametrico"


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
