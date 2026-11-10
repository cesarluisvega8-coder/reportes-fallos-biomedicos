import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db
from models.equipment import Equipment
from models.location import Location
from models.service import Service
from models.ticket import Ticket
from models.user import AppUser
from schemas.ticket import TicketCreate
from services.ticket_service import create_ticket
from tests.conftest import TEST_PHONE_PREFIXES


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


async def _clean_ticket_test_data(db):
    """Limpia unicamente los registros creados por estos tests."""
    prefixes = ", ".join([f"'{p}%'" for p in TEST_PHONE_PREFIXES])

    await db.execute(
        text(
            f"DELETE FROM service_order_tasks WHERE service_order_id IN ("
            f"SELECT so.id FROM service_orders so JOIN tickets t ON t.id = so.ticket_id "
            f"JOIN app_users u ON u.id = t.reported_by "
            f"WHERE u.phone_number LIKE ANY(ARRAY[{prefixes}])"
            f")"
        )
    )
    await db.execute(
        text(
            f"DELETE FROM service_orders WHERE ticket_id IN ("
            f"SELECT t.id FROM tickets t JOIN app_users u ON u.id = t.reported_by "
            f"WHERE u.phone_number LIKE ANY(ARRAY[{prefixes}])"
            f")"
        )
    )
    await db.execute(
        text(
            f"DELETE FROM ticket_attachments WHERE ticket_id IN ("
            f"SELECT t.id FROM tickets t JOIN app_users u ON u.id = t.reported_by "
            f"WHERE u.phone_number LIKE ANY(ARRAY[{prefixes}])"
            f")"
        )
    )
    await db.execute(
        text(
            f"DELETE FROM tickets WHERE reported_by IN ("
            f"SELECT id FROM app_users WHERE phone_number LIKE ANY(ARRAY[{prefixes}])"
            f")"
        )
    )
    await db.execute(
        text(
            f"DELETE FROM equipment_assignments WHERE equipment_id IN ("
            f"SELECT id FROM equipment WHERE public_identifier LIKE 'EQ-TICKET-%'"
            f")"
        )
    )
    await db.execute(
        text("DELETE FROM equipment WHERE public_identifier LIKE 'EQ-TICKET-%'")
    )
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'LOC-TICKET-%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'SVC-TICKET-%'"))
    await db.execute(
        text(
            f"DELETE FROM app_users WHERE phone_number LIKE ANY(ARRAY[{prefixes}])"
        )
    )
    await db.commit()


async def _seed_ticket_data(db):
    """Crea un usuario, servicio, ubicacion, equipo y dos tickets de prueba."""
    user_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())

    user = AppUser(
        id=user_id,
        phone_number=TEST_PHONE_PREFIXES[0],
        full_name="Ticket Tester",
        position="Medico",
    )
    service = Service(id=service_id, name="SVC-TICKET-UCI")
    location = Location(id=location_id, name="LOC-TICKET-Piso 5")
    equipment = Equipment(
        id=equipment_id,
        internal_code="INT-TICKET-001",
        public_identifier="EQ-TICKET-001",
        name="Ventilador de prueba",
    )

    db.add_all([user, service, location, equipment])
    await db.commit()

    ticket_open = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            reported_by=user_id,
            service_id=service_id,
            service_name_at_report="SVC-TICKET-UCI",
            location_id=location_id,
            location_name_at_report="LOC-TICKET-Piso 5",
            equipment_description="Ventilador de prueba",
            description="Fallo de presion en ventilador",
            clinical_impact=4,
            operational_status="no_funciona",
            photo_url="https://example.com/photo.jpg",
        ),
    )
    ticket_open.status = "ABIERTO"
    ticket_open.priority = "ALTA"

    ticket_closed = await create_ticket(
        db,
        TicketCreate(
            equipment_id=equipment_id,
            reported_by=user_id,
            service_id=service_id,
            service_name_at_report="SVC-TICKET-UCI",
            location_id=location_id,
            location_name_at_report="LOC-TICKET-Piso 5",
            equipment_description="Ventilador de prueba",
            description="Otro fallo menor",
            clinical_impact=2,
            operational_status="funciona_parcialmente",
        ),
    )
    ticket_closed.status = "CERRADO"
    ticket_closed.priority = "BAJA"
    # Forzar fecha de cierre para response_time_hours
    ticket_closed.closed_at = datetime.now(timezone.utc)
    ticket_closed.response_time_hours = 2.5
    await db.commit()

    return {
        "user_id": user_id,
        "service_id": service_id,
        "location_id": location_id,
        "equipment_id": equipment_id,
        "ticket_open_id": ticket_open.id,
        "ticket_closed_id": ticket_closed.id,
    }


async def test_list_tickets_paginated_and_filtered(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    # Listado sin filtros
    response = await client.get("/api/tickets/?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2

    # Filtro por estado ABIERTO
    response = await client.get("/api/tickets/?status=ABIERTO")
    assert response.status_code == 200
    data = response.json()
    assert all(t["status"] == "ABIERTO" for t in data["items"])
    assert any(t["id"] == ids["ticket_open_id"] for t in data["items"])

    # Filtro por prioridad BAJA
    response = await client.get("/api/tickets/?priority=BAJA")
    assert response.status_code == 200
    data = response.json()
    assert all(t["priority"] == "BAJA" for t in data["items"])

    # Busqueda por descripcion
    response = await client.get("/api/tickets/?search=presion")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) >= 1
    assert any("presion" in t["description"].lower() for t in data["items"])

    # Paginacion
    response = await client.get("/api/tickets/?skip=0&limit=1")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["total"] >= 2


async def test_get_ticket_detail_with_relations(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    response = await client.get(f"/api/tickets/{ids['ticket_open_id']}")
    assert response.status_code == 200
    ticket = response.json()
    assert ticket["id"] == ids["ticket_open_id"]
    assert ticket["reporter"]["id"] == ids["user_id"]
    assert ticket["reporter"]["full_name"] == "Ticket Tester"
    assert ticket["equipment"]["id"] == ids["equipment_id"]
    assert ticket["service"]["id"] == ids["service_id"]
    assert ticket["location"]["id"] == ids["location_id"]


async def test_get_ticket_not_found(client, db):
    await _clean_ticket_test_data(db)

    response = await client.get(f"/api/tickets/{uuid.uuid4()}")
    assert response.status_code == 404


async def test_update_ticket_status_and_priority(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    response = await client.patch(
        f"/api/tickets/{ids['ticket_open_id']}",
        json={"status": "EN_PROGRESO", "priority": "MEDIA", "technical_diagnosis": "Requiere cambio de sensor"},
    )
    assert response.status_code == 200
    ticket = response.json()
    assert ticket["status"] == "EN_PROGRESO"
    assert ticket["priority"] == "MEDIA"
    assert ticket["technical_diagnosis"] == "Requiere cambio de sensor"


async def test_close_ticket_sets_closed_at_and_response_time(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    # Forzar created_at hace 4 horas para response_time_hours determinista
    result = await db.execute(select(Ticket).where(Ticket.id == ids["ticket_open_id"]))
    ticket = result.scalar_one()
    ticket.created_at = datetime.now(timezone.utc) - timedelta(hours=4)
    await db.commit()

    response = await client.patch(
        f"/api/tickets/{ids['ticket_open_id']}",
        json={"status": "CERRADO"},
    )
    assert response.status_code == 200
    ticket = response.json()
    assert ticket["status"] == "CERRADO"
    assert ticket["closed_at"] is not None
    assert ticket["response_time_hours"] is not None
    assert ticket["response_time_hours"] >= 4.0


async def test_create_service_order_from_ticket(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    response = await client.post(
        f"/api/tickets/{ids['ticket_open_id']}/service-orders",
        json={
            "order_type": "corrective",
            "status": "pending",
            "tasks": [{"description": "Revisar modulo de presion", "order_index": 1}],
        },
    )
    assert response.status_code == 201
    order = response.json()
    assert order["order_number"].startswith("OS-")
    assert order["ticket_id"] == ids["ticket_open_id"]
    assert order["equipment_id"] == ids["equipment_id"]
    assert order["source"] == "ticket"
    assert len(order["tasks"]) == 1

    # El ticket debe haber pasado a EN_PROGRESO
    response = await client.get(f"/api/tickets/{ids['ticket_open_id']}")
    assert response.status_code == 200
    assert response.json()["status"] == "EN_PROGRESO"

    # Listar ordenes del ticket
    response = await client.get(f"/api/tickets/{ids['ticket_open_id']}/service-orders")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == order["id"]


async def test_create_service_order_from_ticket_rejects_mismatched_equipment(client, db):
    await _clean_ticket_test_data(db)
    ids = await _seed_ticket_data(db)

    other_equipment_id = str(uuid.uuid4())
    response = await client.post(
        f"/api/tickets/{ids['ticket_open_id']}/service-orders",
        json={
            "order_type": "corrective",
            "equipment_id": other_equipment_id,
        },
    )
    assert response.status_code == 400
