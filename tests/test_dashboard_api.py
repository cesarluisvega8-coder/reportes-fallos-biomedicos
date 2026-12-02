from datetime import date, datetime, timedelta, timezone
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.main import app
from core.auth import CurrentUser, get_current_user
from core.database import get_db
from models.equipment import Equipment
from models.equipment_type import EquipmentType
from models.headquarter import Headquarter
from models.location import Location
from models.service import Service
from models.service_order import ServiceOrder
from models.ticket import Ticket
from models.user import AppUser
from schemas.equipment import EquipmentCreate
from schemas.service_order import ServiceOrderCreate
from schemas.ticket import TicketCreate
from services.equipment_crud_service import create_equipment
from services.ticket_service import create_ticket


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


async def _clean_dashboard_test_data(db):
    """Limpia unicamente los registros creados por estos tests."""
    await db.execute(
        text("DELETE FROM service_order_tasks WHERE service_order_id IN ("
             "SELECT id FROM service_orders WHERE order_number LIKE 'OS-DASH-%')")
    )
    await db.execute(text("DELETE FROM service_orders WHERE order_number LIKE 'OS-DASH-%'"))
    await db.execute(text("DELETE FROM ticket_attachments WHERE ticket_id IN ("
             "SELECT id FROM tickets WHERE ticket_number LIKE 'INC-DASH-%')"))
    await db.execute(text("DELETE FROM tickets WHERE ticket_number LIKE 'INC-DASH-%'"))
    await db.execute(text("DELETE FROM equipment_assignments WHERE equipment_id IN ("
             "SELECT id FROM equipment WHERE internal_code LIKE 'DASH-%' OR public_identifier LIKE 'EQ-DASH-%')"))
    await db.execute(text("DELETE FROM equipment WHERE internal_code LIKE 'DASH-%' OR public_identifier LIKE 'EQ-DASH-%'"))
    await db.execute(text("DELETE FROM locations WHERE name LIKE 'LOC-DASH-%'"))
    await db.execute(text("DELETE FROM services WHERE name LIKE 'SVC-DASH-%'"))
    await db.execute(text("DELETE FROM equipment_types WHERE prefix LIKE 'DASH%'"))
    await db.execute(text("DELETE FROM headquarters WHERE name LIKE 'HQ-DASH-%'"))
    await db.execute(text("DELETE FROM app_users WHERE phone_number LIKE '573009990099'"))
    await db.commit()


async def _seed_dashboard_data(db):
    user_id = str(uuid.uuid4())
    headquarter_id = str(uuid.uuid4())
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_type_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())

    user = AppUser(
        id=user_id,
        phone_number="573009990099",
        full_name="Dashboard Tester",
        position="Medico",
    )
    headquarter = Headquarter(id=headquarter_id, name="HQ-DASH-Principal")
    service = Service(id=service_id, name="SVC-DASH-UCI", headquarter_id=headquarter_id)
    location = Location(id=location_id, name="LOC-DASH-Piso 5", headquarter_id=headquarter_id)
    equipment_type = EquipmentType(
        id=equipment_type_id, name="DASH-Monitor", prefix="DASH", next_sequence=1
    )
    equipment = Equipment(
        id=equipment_id,
        internal_code="DASH-001",
        public_identifier="EQ-DASH-001",
        name="Monitor dashboard",
        equipment_type_id=equipment_type_id,
        equipment_type_name="DASH-Monitor",
        headquarter_id=headquarter_id,
        service_id=service_id,
        location_id=location_id,
        criticality="media",
        operational_status="operativo",
        ownership="propio",
    )

    db.add_all([user, headquarter, service, location, equipment_type, equipment])
    await db.commit()

    # 2 tickets abiertos con distinta prioridad y 1 cerrado
    open_high = await create_ticket(
        db,
        TicketCreate(
            ticket_number="INC-DASH-001",
            equipment_id=equipment_id,
            reported_by=user_id,
            service_id=service_id,
            description="Fallo alto",
            clinical_impact=5,
        ),
    )
    open_high.status = "ABIERTO"
    open_high.priority = "ALTA"

    open_low = await create_ticket(
        db,
        TicketCreate(
            ticket_number="INC-DASH-002",
            equipment_id=equipment_id,
            reported_by=user_id,
            service_id=service_id,
            description="Fallo bajo",
            clinical_impact=2,
        ),
    )
    open_low.status = "ABIERTO"
    open_low.priority = "BAJA"

    closed = await create_ticket(
        db,
        TicketCreate(
            ticket_number="INC-DASH-003",
            equipment_id=equipment_id,
            reported_by=user_id,
            service_id=service_id,
            description="Fallo cerrado",
            clinical_impact=3,
        ),
    )
    closed.status = "CERRADO"
    closed.priority = "MEDIA"
    closed.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
    closed.closed_at = datetime.now(timezone.utc)
    closed.response_time_hours = 1.5

    # 1 orden vencida y 1 orden para esta semana
    overdue = ServiceOrder(
        id=str(uuid.uuid4()),
        order_number="OS-DASH-001",
        equipment_id=equipment_id,
        order_type="corrective",
        status="pending",
        scheduled_date=date.today() - timedelta(days=2),
    )
    due_soon = ServiceOrder(
        id=str(uuid.uuid4()),
        order_number="OS-DASH-002",
        equipment_id=equipment_id,
        order_type="preventive",
        status="pending",
        scheduled_date=date.today() + timedelta(days=3),
    )
    db.add_all([overdue, due_soon])

    await db.commit()

    return {
        "user_id": user_id,
        "service_id": service_id,
        "location_id": location_id,
        "equipment_id": equipment_id,
        "ticket_ids": [open_high.id, open_low.id, closed.id],
    }


async def test_dashboard_summary(client, db):
    await _clean_dashboard_test_data(db)
    await _seed_dashboard_data(db)

    response = await client.get("/api/dashboard/summary")
    assert response.status_code == 200
    data = response.json()

    assert data["counts"]["tickets"]["total"] >= 3
    assert data["counts"]["tickets"]["open"] >= 2
    assert data["counts"]["tickets"]["closed"] >= 1
    assert data["counts"]["equipment"]["active"] >= 1
    assert data["work"]["open_total"] >= 2
    assert data["work"]["overdue"] >= 1


async def test_dashboard_tickets_by_priority(client, db):
    await _clean_dashboard_test_data(db)
    await _seed_dashboard_data(db)

    response = await client.get("/api/dashboard/tickets-by-priority")
    assert response.status_code == 200
    data = response.json()

    priorities = {item["priority"]: item["count"] for item in data["items"]}
    assert priorities.get("ALTA", 0) >= 1
    assert priorities.get("BAJA", 0) >= 1


async def test_dashboard_open_work(client, db):
    await _clean_dashboard_test_data(db)
    await _seed_dashboard_data(db)

    response = await client.get("/api/dashboard/open-work?overdue_only=true")
    assert response.status_code == 200
    orders = response.json()
    assert len(orders) >= 1
    assert all(order["scheduled_date"] < str(date.today()) for order in orders)


async def test_dashboard_response_times(client, db):
    await _clean_dashboard_test_data(db)
    await _seed_dashboard_data(db)

    response = await client.get("/api/dashboard/response-times")
    assert response.status_code == 200
    data = response.json()

    assert "response_time_hours_avg" in data
    assert "resolution_time_hours_avg" in data
    assert data["response_time_hours_avg"] >= 0
    assert data["resolution_time_hours_avg"] >= 0
