import json
import uuid
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

from models.conversation import ConversationState
from models.user import User
from states.idle import IdleState
from states.register import RegisterNameState, RegisterRoleState
from states.ticket_flow import (
    WaitingServiceState,
    WaitingEquipmentState,
    WaitingLocationState,
    WaitingDescriptionState,
    WaitingPhotoState,
    WaitingPhotoUploadState,
    WaitingImpactState,
    WaitingOperationalStatusState,
    WaitingPatientIncidentState,
    WaitingStaffIncidentState,
    WaitingConfirmationState,
)

STATES = {
    "IDLE": IdleState(),
    "REGISTER_NAME": RegisterNameState(),
    "REGISTER_ROLE": RegisterRoleState(),
    "WAITING_SERVICE": WaitingServiceState(),
    "WAITING_EQUIPMENT": WaitingEquipmentState(),
    "WAITING_LOCATION": WaitingLocationState(),
    "WAITING_DESCRIPTION": WaitingDescriptionState(),
    "WAITING_PHOTO": WaitingPhotoState(),
    "WAITING_PHOTO_UPLOAD": WaitingPhotoUploadState(),
    "WAITING_IMPACT": WaitingImpactState(),
    "WAITING_OPERATIONAL_STATUS": WaitingOperationalStatusState(),
    "WAITING_PATIENT_INCIDENT": WaitingPatientIncidentState(),
    "WAITING_STAFF_INCIDENT": WaitingStaffIncidentState(),
    "WAITING_CONFIRMATION": WaitingConfirmationState(),
}

BUTTON_ID_MAP = {
    "start_yes": "SI",
    "start_no": "NO",
    "photo_si": "SI",
    "photo_no": "NO",
    "impact_1": "1",
    "impact_2": "2",
    "impact_3": "3",
    "impact_4": "4",
    "impact_5": "5",
    "op_1": "1",
    "op_2": "2",
    "op_3": "3",
    "op_4": "4",
    "patient_si": "SI",
    "patient_no": "NO",
    "staff_si": "SI",
    "staff_no": "NO",
    "confirm_si": "SI",
    "confirm_no": "NO",
}


def resolve_button_id(message: str) -> str:
    """Map a button/list ID back to the text response the state expects."""
    return BUTTON_ID_MAP.get(message, message)


async def get_conversation_state(db: AsyncSession, phone_number: str) -> ConversationState:
    result = await db.execute(
        select(ConversationState).where(ConversationState.phone_number == phone_number)
    )
    state = result.scalar_one_or_none()

    if not state:
        state = ConversationState(
            id=str(uuid.uuid4()),
            phone_number=phone_number,
            current_state="IDLE",
            collected_data="{}",
        )
        db.add(state)
        await db.commit()
        await db.refresh(state)

    return state


async def get_user_by_phone(db: AsyncSession, phone_number: str) -> User | None:
    result = await db.execute(select(User).where(User.phone_number == phone_number))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, phone_number: str, name: str, role: str) -> User:
    user = User(id=str(uuid.uuid4()), phone_number=phone_number, name=name, role=role)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def process_message(db: AsyncSession, phone_number: str, message: str) -> dict:
    """Process a message and return {"text": str, "buttons": list|None, "list": dict|None}"""
    message = resolve_button_id(message)

    state = await get_conversation_state(db, phone_number)

    data = json.loads(state.collected_data) if state.collected_data else {}
    data["response"] = message

    current_state_handler = STATES.get(state.current_state)
    if not current_state_handler:
        return {"text": "Error: Estado no válido. Iniciando de nuevo.", "buttons": None, "list": None}

    validation = current_state_handler.validate_response(message, data)
    if validation is not True:
        return {"text": validation, "buttons": None, "list": None}

    data = current_state_handler.process_response(message, data)
    next_state_name = current_state_handler.get_next_state(data)

    if next_state_name == "TICKET_CREATED":
        user = await get_user_by_phone(db, phone_number)
        if not user:
            user = await create_user(db, phone_number, data.get("user_name", ""), data.get("user_role", ""))

        from schemas.ticket import TicketCreate
        from services.ticket_service import create_ticket as create_ticket_in_db

        ticket_data = TicketCreate(
            user_id=user.id,
            service_area=data.get("service_area", ""),
            equipment_name=data.get("equipment_name", ""),
            equipment_location=data.get("equipment_location", ""),
            description=data.get("description", ""),
            photo_url=data.get("photo_url"),
            clinical_impact=data.get("clinical_impact", 1),
            operational_status=data.get("operational_status", ""),
            patient_incident="si" if data.get("patient_incident") else "no",
            staff_incident="si" if data.get("staff_incident") else "no",
        )
        ticket = await create_ticket_in_db(db, ticket_data)

        try:
            from services.google_sheets_service import add_ticket_row, ensure_headers
            ensure_headers()
            add_ticket_row(ticket, user.name or phone_number)
            logger.info(f"Ticket {ticket.id} sincronizado a Google Sheets")
        except Exception as e:
            logger.error(f"Error sincronizando ticket a Sheets: {type(e).__name__}: {e}")

        state.current_state = "IDLE"
        state.collected_data = "{}"
        await db.commit()

        return {
            "text": (
                "✅ *Reporte enviado exitosamente*\n\n"
                "Su incidencia ha sido registrada. "
                "El equipo de Ingeniería Biomédica la revisará pronto.\n\n"
                "Si desea crear otro reporte, seleccione la opción abajo."
            ),
            "buttons": [
                {"id": "start_yes", "title": "Nuevo reporte"},
                {"id": "start_no", "title": "Finalizar"},
            ],
            "list": None,
        }

    next_state_handler = STATES.get(next_state_name)
    if not next_state_handler:
        return {"text": "Error del sistema. Por favor intente de nuevo.", "buttons": None, "list": None}

    state.current_state = next_state_name
    state.collected_data = json.dumps(data)
    await db.commit()

    if current_state_handler.name == "IDLE":
        msg = current_state_handler.get_welcome_message(data)
        buttons = current_state_handler.get_buttons(data)
        return {"text": msg, "buttons": buttons, "list": None}

    msg = next_state_handler.get_welcome_message(data)
    buttons = next_state_handler.get_buttons(data)
    list_opts = next_state_handler.get_list_options(data)
    return {"text": msg, "buttons": buttons, "list": list_opts}
