import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db
from schemas.equipment import EquipmentCreate
from services.equipment_crud_service import create_equipment


@pytest_asyncio.fixture
async def admin_client(db):
    async def _override_get_db():
        yield db

    async def _override_get_current_user():
        yield CurrentUser(
            auth_user_id=uuid.uuid4(),
            role="admin",
            full_name="Test Admin",
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_get_current_user
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def viewer_client(db):
    async def _override_get_db():
        yield db

    async def _override_get_current_user():
        yield CurrentUser(
            auth_user_id=uuid.uuid4(),
            role="viewer",
            full_name="Test Viewer",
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


async def _clean_inventory_test_data(db):
    await db.execute(
        text("DELETE FROM equipment_assignments WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'INV%')")
    )
    await db.execute(text("DELETE FROM equipment WHERE internal_code LIKE 'INV%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'INV-%'"))
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'INV-%'"))
    await db.execute(text("DELETE FROM equipment_types WHERE prefix LIKE 'INV%'"))
    await db.execute(text("DELETE FROM headquarters WHERE name LIKE 'INV-%'"))
    await db.commit()


async def _seed_inventory_catalogs(db):
    headquarter_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    type1_id = str(uuid.uuid4())
    type2_id = str(uuid.uuid4())

    await db.execute(
        text("INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'INV-Sede de prueba', TRUE)"),
        {"id": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'INV-UCI', :hq, TRUE)"),
        {"id": service_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'INV-Piso 3', :hq, TRUE)"),
        {"id": location_id, "hq": headquarter_id},
    )
    await db.execute(
        text("INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'INV-Monitor', 'INVM', 1, TRUE)"),
        {"id": type1_id},
    )
    await db.execute(
        text("INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'INV-Desfibrilador', 'INVD', 1, TRUE)"),
        {"id": type2_id},
    )
    await db.commit()
    return headquarter_id, service_id, location_id, type1_id, type2_id


async def test_headquarter_crud(admin_client, db):
    await _clean_inventory_test_data(db)
    response = await admin_client.post("/api/headquarters/", json={"name": "INV-Test HQ"})
    assert response.status_code == 201
    hq = response.json()
    assert hq["name"] == "INV-Test HQ"

    response = await admin_client.get("/api/headquarters/")
    assert response.status_code == 200
    assert any(h["id"] == hq["id"] for h in response.json()["items"])


async def test_equipment_type_generates_internal_code(admin_client, db):
    await _clean_inventory_test_data(db)
    response = await admin_client.post("/api/equipment-types/", json={"name": "INV-Ventilador", "prefix": "INVV"})
    assert response.status_code == 201
    equipment_type = response.json()
    assert equipment_type["prefix"] == "INVV"

    headquarter_id, service_id, location_id, _, _ = await _seed_inventory_catalogs(db)
    equipment = await create_equipment(
        db,
        EquipmentCreate(
            name="Ventilador de prueba",
            equipment_type_id=equipment_type["id"],
            headquarter_id=headquarter_id,
            service_id=service_id,
            location_id=location_id,
            criticality="alta",
            operational_status="operativo",
            ownership="propio",
        ),
    )
    assert equipment.internal_code == "INVV-001"


async def test_service_requires_headquarter(admin_client, db):
    await _clean_inventory_test_data(db)
    response = await admin_client.post("/api/services/", json={"name": "INV-Orphan"})
    assert response.status_code == 422


async def test_inventory_grouped_views(admin_client, db):
    await _clean_inventory_test_data(db)
    headquarter_id, service_id, location_id, type1_id, type2_id = await _seed_inventory_catalogs(db)

    eq1 = await create_equipment(
        db,
        EquipmentCreate(
            name="Monitor A",
            equipment_type_id=type1_id,
            headquarter_id=headquarter_id,
            service_id=service_id,
            location_id=location_id,
            criticality="media",
            operational_status="operativo",
            ownership="propio",
        ),
    )
    eq2 = await create_equipment(
        db,
        EquipmentCreate(
            name="Desfibrilador A",
            equipment_type_id=type2_id,
            headquarter_id=headquarter_id,
            service_id=service_id,
            location_id=location_id,
            criticality="alta",
            operational_status="operativo",
            ownership="comodato",
            contract_reference="CT-2026-001",
        ),
    )

    response = await admin_client.get("/api/equipment/inventory/by-service")
    assert response.status_code == 200
    by_service = response.json()["groups"]
    test_group = next(
        (g for g in by_service if g["service_name"] == "INV-UCI" and g["headquarter_name"] == "INV-Sede de prueba"),
        None,
    )
    assert test_group is not None
    assert test_group["equipment_count"] == 2
    assert {eq["id"] for eq in test_group["equipment"]} == {eq1.id, eq2.id}

    response = await admin_client.get("/api/equipment/inventory/by-type")
    assert response.status_code == 200
    by_type = response.json()["groups"]
    test_type_groups = [
        g for g in by_type
        if g["headquarter_name"] == "INV-Sede de prueba"
        and g["equipment_type_name"] in ("INV-Monitor", "INV-Desfibrilador")
    ]
    assert len(test_type_groups) == 2
    assert sum(g["equipment_count"] for g in test_type_groups) == 2

    response = await admin_client.get("/api/equipment/inventory/service-categories")
    assert response.status_code == 200
    service_category = next(
        group
        for group in response.json()["groups"]
        if group["service_id"] == service_id
    )
    assert service_category["equipment_count"] == 2
    assert service_category["high_criticality_count"] == 1
    assert service_category["out_of_service_count"] == 0

    response = await admin_client.get(
        f"/api/equipment/inventory/service-categories?headquarter_id={headquarter_id}"
    )
    assert response.status_code == 200
    filtered = response.json()["groups"]
    assert len(filtered) == 1
    assert filtered[0]["service_id"] == service_id

    response = await admin_client.get("/api/equipment/inventory/type-categories")
    assert response.status_code == 200
    type_categories = [
        group
        for group in response.json()["groups"]
        if group["equipment_type_id"] in {type1_id, type2_id}
    ]
    assert len(type_categories) == 2
    assert all(group["equipment_count"] == 1 for group in type_categories)

    response = await admin_client.get("/api/equipment/inventory/headquarter-categories")
    assert response.status_code == 200
    headquarter_category = next(
        group
        for group in response.json()["groups"]
        if group["headquarter_id"] == headquarter_id
    )
    assert headquarter_category["equipment_count"] == 2
    assert headquarter_category["service_count"] == 1
    assert headquarter_category["high_criticality_count"] == 1


async def test_viewer_cannot_create_catalog(viewer_client, db):
    await _clean_inventory_test_data(db)
    response = await viewer_client.post("/api/headquarters/", json={"name": "INV-Viewer HQ"})
    assert response.status_code == 403


async def test_equipment_detail_includes_relations(admin_client, db):
    await _clean_inventory_test_data(db)
    headquarter_id, service_id, location_id, type1_id, _ = await _seed_inventory_catalogs(db)
    equipment = await create_equipment(
        db,
        EquipmentCreate(
            name="Monitor B",
            equipment_type_id=type1_id,
            headquarter_id=headquarter_id,
            service_id=service_id,
            location_id=location_id,
            criticality="media",
            operational_status="operativo",
            ownership="propio",
        ),
    )

    response = await admin_client.get(f"/api/equipment/{equipment.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["service"]["name"] == "INV-UCI"
    assert data["headquarter"]["name"] == "INV-Sede de prueba"
    assert data["location"]["name"] == "INV-Piso 3"
    assert data["equipment_type"]["name"] == "INV-Monitor"
