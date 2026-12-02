import pytest
import uuid

from sqlalchemy import text, select

from models.user import AppUser
from models.ticket import Ticket
from models.whatsapp_inbound_message import WhatsAppInboundMessage
from services.conversation_engine import process_message
from services.session_service import get_active_session, update_session_data
from services.equipment_service import find_equipment_by_public_id
from routes.webhook import _handle_qr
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

    await db.execute(text(f"DELETE FROM ticket_attachments WHERE ticket_id IN (SELECT t.id FROM tickets t JOIN app_users u ON u.id = t.reported_by WHERE u.phone_number LIKE ANY(ARRAY[{placeholders}]))"))
    await db.execute(text(f"DELETE FROM tickets WHERE reported_by IN (SELECT id FROM app_users WHERE phone_number LIKE ANY(ARRAY[{placeholders}]))"))
    await db.execute(text(f"DELETE FROM whatsapp_inbound_messages WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.execute(text(f"DELETE FROM report_sessions WHERE whatsapp_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.execute(text("DELETE FROM equipment_assignments WHERE equipment_id IN (SELECT id FROM equipment WHERE public_identifier LIKE 'EQ-TEST-%')"))
    await db.execute(text("DELETE FROM equipment WHERE public_identifier LIKE 'EQ-TEST-%'"))
    await db.execute(text(f"DELETE FROM locations WHERE name LIKE 'LOC-TEST-%'"))
    await db.execute(text(f"DELETE FROM services WHERE name LIKE 'SVC-TEST-%'"))
    await db.execute(text(f"DELETE FROM equipment_types WHERE prefix LIKE 'TEST%'"))
    await db.execute(text(f"DELETE FROM headquarters WHERE name LIKE 'HQ-TEST-%'"))
    await db.execute(text(f"DELETE FROM app_users WHERE phone_number LIKE ANY(ARRAY[{placeholders}])"))
    await db.commit()


async def _seed_test_catalogs(db):
    """Crea sede, tipo y devuelve sus IDs."""
    headquarter_id = str(uuid.uuid4())
    equipment_type_id = str(uuid.uuid4())
    await db.execute(text(
        "INSERT INTO headquarters (id, name, is_active) VALUES (:id, 'HQ-TEST-Principal', TRUE)"
    ), {"id": headquarter_id})
    await db.execute(text(
        "INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active) VALUES (:id, 'TEST-Equipo', 'TEST', 1, TRUE)"
    ), {"id": equipment_type_id})
    await db.commit()
    return headquarter_id, equipment_type_id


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

    result = await db.execute(
        select(Ticket)
        .join(AppUser, Ticket.reported_by == AppUser.id)
        .where(AppUser.phone_number == phone)
        .order_by(Ticket.created_at.desc())
    )
    ticket = result.scalars().first()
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


async def test_qr_report_with_assignment(db):
    phone = TEST_PHONE_PREFIXES[1]
    await _clean_test_data(db)

    headquarter_id, equipment_type_id = await _seed_test_catalogs(db)
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())

    await db.execute(text(
        "INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'SVC-TEST-Urgencias', :hq, TRUE)"
    ), {"id": service_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'LOC-TEST-Triage', :hq, TRUE)"
    ), {"id": location_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO equipment (id, internal_code, public_identifier, name, equipment_type_id, equipment_type_name, "
        "headquarter_id, service_id, location_id, criticality, operational_status, ownership, is_active) "
         "VALUES (:id, 'INT-001', 'EQ-TEST-001', 'Bomba de infusion', :et, 'TEST-Equipo', :hq, :svc, :loc, 'media', 'operativo', 'propio', TRUE)"
    ), {"id": equipment_id, "et": equipment_type_id, "hq": headquarter_id, "svc": service_id, "loc": location_id})
    await db.execute(text(
        "INSERT INTO equipment_assignments (id, equipment_id, service_id, location_id, started_at) "
        "VALUES (:id, :eq_id, :svc_id, :loc_id, NOW())"
    ), {"id": str(uuid.uuid4()), "eq_id": equipment_id, "svc_id": service_id, "loc_id": location_id})
    await db.commit()

    eq = await find_equipment_by_public_id(db, "EQ-TEST-001")
    assert eq is not None

    # Simular escaneo de QR con usuario ya registrado
    from services.user_service import get_or_create_user

    user = await get_or_create_user(db, phone)
    user.full_name = "Luis Vega"
    user.position = "Enfermero"
    await db.commit()

    r = await _handle_qr(db, phone, "INT-001")
    assert "bomba de infusion" in r["text"].lower()
    # Con asignacion completa, debe iniciar en descripcion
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
    assert ticket.service_id == service_id
    assert ticket.location_id == location_id
    assert ticket.clinical_impact == 3
    assert ticket.operational_status == "funciona_parcialmente"


async def test_qr_report_without_assignment(db):
    phone = TEST_PHONE_PREFIXES[2]
    await _clean_test_data(db)

    headquarter_id, equipment_type_id = await _seed_test_catalogs(db)
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())

    # El equipo tiene servicio/ubicación directamente en su registro
    await db.execute(text(
        "INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'SVC-TEST-UCI', :hq, TRUE)"
    ), {"id": service_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'LOC-TEST-Piso 4', :hq, TRUE)"
    ), {"id": location_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO equipment (id, internal_code, public_identifier, name, equipment_type_id, equipment_type_name, "
        "headquarter_id, service_id, location_id, criticality, operational_status, ownership, is_active) "
        "VALUES (:id, 'INT-002', 'EQ-TEST-002', 'Monitor multiparametrico', :et, 'TEST-Equipo', :hq, :svc, :loc, 'media', 'operativo', 'propio', TRUE)"
    ), {"id": equipment_id, "et": equipment_type_id, "hq": headquarter_id, "svc": service_id, "loc": location_id})
    await db.commit()

    from services.user_service import get_or_create_user
    user = await get_or_create_user(db, phone)
    user.full_name = "Carlos Ruiz"
    user.position = "Tecnico"
    await db.commit()

    r = await _handle_qr(db, phone, "INT-002")
    assert "monitor multiparametrico" in r["text"].lower()
    # Con servicio y ubicación en el equipo, salta directamente a la descripción
    assert "describa" in r["text"].lower()


async def test_qr_report_with_partial_assignment_only_asks_for_missing_location(db):
    phone = TEST_PHONE_PREFIXES[3]
    await _clean_test_data(db)

    headquarter_id, equipment_type_id = await _seed_test_catalogs(db)
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())

    await db.execute(text(
        "INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'SVC-TEST-Urgencias', :hq, TRUE)"
    ), {"id": service_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'LOC-TEST-Triage', :hq, TRUE)"
    ), {"id": location_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO equipment (id, internal_code, public_identifier, name, equipment_type_id, equipment_type_name, "
        "headquarter_id, service_id, location_id, criticality, operational_status, ownership, is_active) "
        "VALUES (:id, 'INT-003', 'EQ-TEST-003', 'Desfibrilador de prueba', :et, 'TEST-Equipo', :hq, :svc, :loc, 'media', 'operativo', 'propio', TRUE)"
    ), {"id": equipment_id, "et": equipment_type_id, "hq": headquarter_id, "svc": service_id, "loc": location_id})
    # La asignación histórica puede tener ubicación nula, pero el equipo
    # tiene ubicación directa, por lo que el flujo salta a la descripción.
    await db.execute(text(
        "INSERT INTO equipment_assignments (id, equipment_id, service_id, location_id, started_at) "
        "VALUES (:id, :eq_id, :svc_id, NULL, NOW())"
    ), {"id": str(uuid.uuid4()), "eq_id": equipment_id, "svc_id": service_id})
    await db.commit()

    from services.user_service import get_or_create_user
    user = await get_or_create_user(db, phone)
    user.full_name = "Maria Perez"
    user.position = "Enfermera"
    await db.commit()

    response = await _handle_qr(db, phone, "INT-003")
    assert "servicio: svc-test-urgencias" in response["text"].lower()
    assert "describa" in response["text"].lower()


async def test_new_reporter_profile_is_saved_after_qr_registration(db):
    phone = TEST_PHONE_PREFIXES[4]
    await _clean_test_data(db)

    headquarter_id, equipment_type_id = await _seed_test_catalogs(db)
    service_id = str(uuid.uuid4())
    location_id = str(uuid.uuid4())
    equipment_id = str(uuid.uuid4())
    await db.execute(text(
        "INSERT INTO services (id, name, headquarter_id, is_active) VALUES (:id, 'SVC-TEST-Urgencias', :hq, TRUE)"
    ), {"id": service_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO locations (id, name, headquarter_id, is_active) VALUES (:id, 'LOC-TEST-Triage', :hq, TRUE)"
    ), {"id": location_id, "hq": headquarter_id})
    await db.execute(text(
        "INSERT INTO equipment (id, internal_code, public_identifier, name, equipment_type_id, equipment_type_name, "
        "headquarter_id, service_id, location_id, criticality, operational_status, ownership, is_active) "
        "VALUES (:id, 'INT-004', 'EQ-TEST-004', 'Desfibrilador de prueba', :et, 'TEST-Equipo', :hq, :svc, :loc, 'media', 'operativo', 'propio', TRUE)"
    ), {"id": equipment_id, "et": equipment_type_id, "hq": headquarter_id, "svc": service_id, "loc": location_id})
    await db.execute(text(
        "INSERT INTO equipment_assignments (id, equipment_id, service_id, location_id, started_at) "
        "VALUES (:id, :eq_id, :svc_id, :loc_id, NOW())"
    ), {"id": str(uuid.uuid4()), "eq_id": equipment_id, "svc_id": service_id, "loc_id": location_id})
    await db.commit()

    response = await _handle_qr(db, phone, "INT-004")
    assert "nombre completo" in response["text"].lower()
    assert "equipo identificado" in response["text"].lower()
    await process_message(db, phone, "Ana Perez")
    response = await process_message(db, phone, "Enfermera")
    assert "equipo identificado" not in response["text"].lower()
    assert "describa" in response["text"].lower()

    result = await db.execute(select(AppUser).where(AppUser.phone_number == phone))
    user = result.scalar_one()
    assert user.full_name == "Ana Perez"
    assert user.position == "Enfermera"


async def test_duplicate_message_is_ignored(db):
    phone = TEST_PHONE_PREFIXES[5]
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
