import pytest
import uuid

from sqlalchemy import text, select

from models.user import AppUser
from models.equipment import Equipment
from models.report_session import ReportSession
from models.ticket import Ticket
from models.whatsapp_inbound_message import WhatsAppInboundMessage
from services.conversation_engine import process_message
from services.session_service import get_active_session, update_session_data
from services.equipment_service import find_equipment_by_public_id
from tests.conftest import TEST_PHONE_PREFIXES


pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not pytest.importorskip("os").getenv("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL no esta configurada; omitiendo tests de integracion para proteger datos reales",
    ),
]


async def _clean_test_data(db):
    """Borra unicamente los registros creados por los tests de integracion.

    Nunca ejecuta DELETE sin WHERE sobre tablas reales.
    """
    placeholders = ", ".join([f"'{p}%'" for p in TEST_PHONE_PREFIXES])

    await db.execute(text(f"DELETE FROM ticket_attachments WHERE ticket_id IN (SELECT id FROM tickets WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}]))"))
    await db.execute(text(f"DELETE FROM tickets WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.execute(text(f"DELETE FROM whatsapp_inbound_messages WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.execute(text(f"DELETE FROM report_sessions WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.execute(text(f"DELETE FROM equipment_assignments WHERE assigned_by IN (SELECT id FROM app_users WHERE phone_number LIKE ANY(ARRAY[{placeholders}]))"))
    await db.execute(text(f"DELETE FROM equipment WHERE public_identifier LIKE 'EQ-TEST-%'"))
    await db.execute(text(f"DELETE FROM locations WHERE name LIKE 'LOC-TEST-%'"))
    await db.execute(text(f"DELETE FROM services WHERE name LIKE 'SVC-TEST-%'"))
    await db.execute(text(f"DELETE FROM app_users WHERE phone_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.commit()


async def test_complete_direct_report_flow(db):
    phone = TEST_PHONE_PREFIXES[0]
    await _clean_test_data(db)

    r = await process_message(db, phone, "Hola")
    assert "nombre completo" in r["text"].lower()

    r = await process_message(db, phone, "Ana Garcia")
    assert "cargo" in r["text"].lower()

    r = await process_message(db, phone, "Medico")
    assert "servicio" in r["text"].lower()

    r = await process_message(db, phone, "UCI")
    assert "encuentra ubicado" in r["text"].lower()

    r = await process_message(db, phone, "Piso 4")
    assert "equipo" in r["text"].lower()

    r = await process_message(db, phone, "Ventilador")
    assert "describa" in r["text"].lower()

    r = await process_message(db, phone, "No mantiene la presion de PEEP")
    assert "obligatoria" in r["text"].lower()

    session = await get_active_session(db, phone)
    temp = dict(session.temporary_data or {})
    temp["photo_url"] = "https://example.com/photo.jpg"
    await update_session_data(db, session, temporary_data=temp)
    r = await process_message(db, phone, "__PHOTO_RECEIVED__")
    assert "impacto" in r["text"].lower()

    r = await process_message(db, phone, "5")
    assert "estado operativo" in r["text"].lower()

    r = await process_message(db, phone, "1")
    assert "confirmar" in r["text"].lower()

    r = await process_message(db, phone, "SI")
    assert "reporte enviado" in r["text"].lower()

    result = await db.execute(select(Ticket).where(Ticket.reported_by.is_not(None)))
    ticket = result.scalar_one_or_none()
    assert ticket is not None
    assert ticket.ticket_number.startswith("INC-")
    assert ticket.clinical_impact == 5
    assert ticket.operational_status == "no_funciona"
    assert ticket.photo_url is not None

    result = await db.execute(select(AppUser).where(AppUser.phone_number == phone))
    user = result.scalar_one_or_none()
    assert user is not None
    assert user.full_name == "Ana Garcia"
    assert user.position == "Medico"


async def test_qr_report_with_existing_equipment(db):
    phone = TEST_PHONE_PREFIXES[1]
    await _clean_test_data(db)

    equipment_id = str(uuid.uuid4())
    await db.execute(text(
        "INSERT INTO equipment (id, internal_code, public_identifier, name, is_active) "
        "VALUES (:id, 'INT-TEST', 'EQ-TEST-001', 'Bomba de infusion', TRUE)"
    ), {"id": equipment_id})
    await db.commit()

    eq = await find_equipment_by_public_id(db, "EQ-TEST-001")
    assert eq is not None

    from services.user_service import get_or_create_user
    from services.session_service import create_session
    from states.ticket_flow import WaitingServiceAreaState

    user = await get_or_create_user(db, phone)
    temp = {"user_name": "Luis Vega", "user_role": "Enfermero", "equipment_name": eq.name}
    session = await create_session(
        db,
        whatsapp_number=phone,
        current_state="WAITING_SERVICE_AREA",
        identification_source="qr",
        equipment_id=eq.id,
        temporary_data=temp,
        app_user_id=user.id,
    )

    handler = WaitingServiceAreaState()
    msg = handler.get_welcome_message(temp)
    assert "servicio" in msg.lower()

    r = await process_message(db, phone, "Urgencias")
    assert "encuentra ubicado" in r["text"].lower()

    r = await process_message(db, phone, "Triage")
    # Como el equipo ya esta identificado, saltamos a descripcion
    assert "describa" in r["text"].lower()

    r = await process_message(db, phone, "Error de flujo en la bomba")
    assert "obligatoria" in r["text"].lower()

    session = await get_active_session(db, phone)
    temp = dict(session.temporary_data or {})
    temp["photo_url"] = "https://example.com/qr-photo.jpg"
    await update_session_data(db, session, temporary_data=temp)
    r = await process_message(db, phone, "__PHOTO_RECEIVED__")
    assert "impacto" in r["text"].lower()

    r = await process_message(db, phone, "3")
    assert "estado operativo" in r["text"].lower()

    r = await process_message(db, phone, "2")
    assert "confirmar" in r["text"].lower()

    r = await process_message(db, phone, "SI")
    assert "reporte enviado" in r["text"].lower()

    result = await db.execute(select(Ticket).order_by(Ticket.created_at.desc()))
    ticket = result.scalars().first()
    assert ticket is not None
    assert ticket.equipment_id == equipment_id
    assert ticket.clinical_impact == 3
    assert ticket.operational_status == "funciona_parcialmente"


async def test_duplicate_message_is_ignored(db):
    phone = TEST_PHONE_PREFIXES[2]
    await _clean_test_data(db)

    # Primer mensaje crea sesion
    r1 = await process_message(db, phone, "Hola")
    assert "nombre completo" in r1["text"].lower()

    # Simular que el mensaje ya fue marcado como procesado
    wa_id = "wamid.duplicate.test"
    record = WhatsAppInboundMessage(
        id=str(uuid.uuid4()),
        whatsapp_message_id=wa_id,
        whatsapp_number=phone,
        message_type="text",
    )
    db.add(record)
    await db.commit()

    from services.whatsapp_inbound_service import was_message_processed
    assert await was_message_processed(db, wa_id) is True
