import logging
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

from schemas.ticket import TicketCreate
from services.user_service import get_or_create_user, get_user_by_phone, update_user
from schemas.user import AppUserUpdate
from services.session_service import (
    get_active_session,
    create_session,
    cancel_active_sessions,
    complete_session,
    update_session_data,
)
from services.ticket_service import create_ticket
from states.idle import IdleState
from states.register import RegisterNameState, RegisterRoleState
from states.ticket_flow import (
    WaitingServiceAreaState,
    WaitingLocationState,
    WaitingEquipmentDescriptionState,
    WaitingDescriptionState,
    WaitingPhotoState,
    WaitingImpactState,
    WaitingOperationalStatusState,
    WaitingConfirmationState,
)

STATES = {
    "IDLE": IdleState(),
    "WAITING_REGISTER_NAME": RegisterNameState(),
    "WAITING_REGISTER_ROLE": RegisterRoleState(),
    "WAITING_SERVICE_AREA": WaitingServiceAreaState(),
    "WAITING_LOCATION": WaitingLocationState(),
    "WAITING_EQUIPMENT_DESCRIPTION": WaitingEquipmentDescriptionState(),
    "WAITING_DESCRIPTION": WaitingDescriptionState(),
    "WAITING_PHOTO": WaitingPhotoState(),
    "WAITING_IMPACT": WaitingImpactState(),
    "WAITING_OPERATIONAL_STATUS": WaitingOperationalStatusState(),
    "WAITING_CONFIRMATION": WaitingConfirmationState(),
}

BUTTON_ID_MAP = {
    # Botones de bienvenida (compatibilidad con flujos anteriores)
    "start_yes": "SI",
    "start_no": "NO",
    # Gestión de sesión activa
    "session_continue": "CONTINUAR",
    "session_cancel": "CANCELAR",
    # Impacto clínico
    "impact_1": "1",
    "impact_2": "2",
    "impact_3": "3",
    "impact_4": "4",
    "impact_5": "5",
    # Estado operativo
    "op_1": "1",
    "op_2": "2",
    "op_3": "3",
    "op_4": "4",
    # Confirmación final
    "confirm_si": "SI",
    "confirm_no": "NO",
}


def resolve_button_id(message: str) -> str:
    """Mapea IDs de botones/listas de WhatsApp al valor textual esperado."""
    return BUTTON_ID_MAP.get(message, message)


async def process_message(
    db: AsyncSession, phone_number: str, message: str
) -> dict:
    """Procesa un mensaje y retorna {"text": str, "buttons": list|None, "list": dict|None}."""
    message = resolve_button_id(message.strip())

    active_session = await get_active_session(db, phone_number)
    if active_session:
        return await _handle_active_session(db, phone_number, message, active_session)

    return await _start_new_session(db, phone_number)


async def _handle_active_session(
    db: AsyncSession, phone_number: str, message: str, session
) -> dict:
    """Gestiona mensajes cuando ya existe una sesión activa."""
    normalized = message.upper()

    # Permitir reiniciar o continuar sesión
    if normalized in ["CANCELAR", "CANCEL"]:
        await cancel_active_sessions(db, phone_number)
        return {
            "text": "Reporte cancelado. Puede iniciar uno nuevo cuando lo necesite.",
            "buttons": None,
            "list": None,
        }

    if normalized in ["CONTINUAR", "CONTINUE"]:
        handler = STATES.get(session.current_state)
        if not handler:
            await cancel_active_sessions(db, phone_number)
            return {"text": "Estado desconocido. Iniciando de nuevo.", "buttons": None, "list": None}
        return {
            "text": handler.get_welcome_message(session.temporary_data or {}),
            "buttons": handler.get_buttons(session.temporary_data or {}),
            "list": handler.get_list_options(session.temporary_data or {}),
        }

    # Mensaje interno de foto recibida: avanzar directamente
    if message == "__PHOTO_RECEIVED__":
        return await _handle_photo_received(db, phone_number, session)

    # Procesar mensaje normal dentro del flujo activo
    handler = STATES.get(session.current_state)
    if not handler:
        await cancel_active_sessions(db, phone_number)
        return {"text": "Error: estado no válido. Iniciando de nuevo.", "buttons": None, "list": None}

    data = dict(session.temporary_data or {})
    data["response"] = message

    validation = handler.validate_response(message, data)
    if validation is not True:
        # Respuesta inválida: repetir la pregunta y ofrecer continuar/cancelar
        return {
            "text": (
                f"{validation}\n\n"
                "Tiene un reporte en curso. Responda *continuar* para seguir "
                "o *cancelar* para descartarlo."
            ),
            "buttons": [
                {"id": "session_continue", "title": "Continuar"},
                {"id": "session_cancel", "title": "Cancelar"},
            ],
            "list": None,
        }

    data = handler.process_response(message, data)
    next_state_name = handler.get_next_state(data)

    # Persistir nombre y cargo al completar el registro
    if (
        session.current_state == "WAITING_REGISTER_ROLE"
        and next_state_name == "WAITING_SERVICE_AREA"
        and session.app_user_id
    ):
        await _persist_user_profile(db, session.app_user_id, data)

    if next_state_name == "REPORT_CREATED":
        return await _create_report(db, session, data)

    if next_state_name == "IDLE":
        await cancel_active_sessions(db, phone_number)
        return {
            "text": "Reporte cancelado. Puede iniciar uno nuevo cuando lo necesite.",
            "buttons": None,
            "list": None,
        }

    next_handler = STATES.get(next_state_name)
    if not next_handler:
        await cancel_active_sessions(db, phone_number)
        return {"text": "Error del sistema. Por favor intente de nuevo.", "buttons": None, "list": None}

    await update_session_data(db, session, state=next_state_name, temporary_data=data)

    return {
        "text": next_handler.get_welcome_message(data),
        "buttons": next_handler.get_buttons(data),
        "list": next_handler.get_list_options(data),
    }


async def _persist_user_profile(db: AsyncSession, user_id: str, data: dict) -> None:
    """Guarda el nombre y cargo del reportante en app_users."""
    from models.user import AppUser
    from sqlalchemy import select

    result = await db.execute(select(AppUser).where(AppUser.id == user_id))
    user = result.scalar_one_or_none()
    if user:
        await update_user(
            db,
            user,
            AppUserUpdate(
                full_name=data.get("user_name"),
                position=data.get("user_role"),
            ),
        )


async def _handle_photo_received(
    db: AsyncSession, phone_number: str, session
) -> dict:
    """Avanza el flujo después de que el webhook guardó una fotografía."""
    data = dict(session.temporary_data or {})
    data["photo_received"] = True

    handler = STATES.get(session.current_state)
    if not handler:
        await cancel_active_sessions(db, phone_number)
        return {"text": "Error: estado no válido. Iniciando de nuevo.", "buttons": None, "list": None}

    next_state_name = handler.get_next_state(data)

    if next_state_name == "REPORT_CREATED":
        return await _create_report(db, session, data)

    if next_state_name == "IDLE":
        await cancel_active_sessions(db, phone_number)
        return {
            "text": "Reporte cancelado. Puede iniciar uno nuevo cuando lo necesite.",
            "buttons": None,
            "list": None,
        }

    next_handler = STATES.get(next_state_name)
    if not next_handler:
        await cancel_active_sessions(db, phone_number)
        return {"text": "Error del sistema. Por favor intente de nuevo.", "buttons": None, "list": None}

    await update_session_data(db, session, state=next_state_name, temporary_data=data)

    return {
        "text": next_handler.get_welcome_message(data),
        "buttons": next_handler.get_buttons(data),
        "list": next_handler.get_list_options(data),
    }


async def _start_new_session(db: AsyncSession, phone_number: str) -> dict:
    """Crea una sesión nueva y envía la primera pregunta."""
    user = await get_or_create_user(db, phone_number)

    if user.full_name:
        initial_state = "WAITING_SERVICE_AREA"
        temp_data = {"user_name": user.full_name, "user_role": user.position or ""}
    else:
        initial_state = "WAITING_REGISTER_NAME"
        temp_data = {}

    session = await create_session(
        db,
        whatsapp_number=phone_number,
        current_state=initial_state,
        identification_source="none",
        equipment_id=None,
        temporary_data=temp_data,
        app_user_id=user.id,
    )

    handler = STATES.get(initial_state)
    return {
        "text": handler.get_welcome_message(temp_data),
        "buttons": handler.get_buttons(temp_data),
        "list": handler.get_list_options(temp_data),
    }


async def _create_report(db: AsyncSession, session, data: dict) -> dict:
    """Persiste el ticket, cierra la sesión y retorna el mensaje de confirmación."""
    user = await get_user_by_phone(db, session.whatsapp_number)

    ticket_data = TicketCreate(
        ticket_number="PENDING",  # Se reemplaza en ticket_service
        equipment_id=session.equipment_id,
        reported_by=user.id if user else None,
        service_id=None,
        service_name_at_report=data.get("service_area", ""),
        location_id=None,
        location_name_at_report=data.get("equipment_location", ""),
        equipment_description=data.get("equipment_name", ""),
        description=data.get("description", ""),
        clinical_impact=data.get("clinical_impact", 1),
        operational_status=data.get("operational_status", ""),
        photo_url=data.get("photo_url"),
    )

    ticket = await create_ticket(db, ticket_data)
    await complete_session(session)
    await db.commit()

    return {
        "text": (
            "✅ *Reporte enviado exitosamente*\n\n"
            f"Número de reporte: *{ticket.ticket_number}*\n"
            "El equipo de Ingeniería Biomédica lo revisará pronto.\n\n"
            "Si desea crear otro reporte, escriba *reportar*."
        ),
        "buttons": None,
        "list": None,
    }
