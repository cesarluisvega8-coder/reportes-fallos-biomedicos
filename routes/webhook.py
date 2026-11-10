from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import logging
import uuid

logger = logging.getLogger(__name__)

from core.database import get_db
from core.config import settings
from services.whatsapp import (
    send_text_message,
    send_reply_buttons,
    send_list_message,
    download_media,
)
from services.conversation_engine import process_message
from services.storage_service import upload_photo
from services.whatsapp_inbound_service import (
    was_message_processed,
    mark_message_processed,
)
from services.user_service import get_or_create_user
from services.equipment_service import get_equipment_assignment_details
from services.session_service import create_session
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

router = APIRouter()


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


def _mask_phone(phone_number: str) -> str:
    """Enmascara un número de teléfono dejando visibles solo los últimos 3 dígitos."""
    digits = phone_number.strip()
    if len(digits) <= 4:
        return "***" + digits[-3:] if len(digits) >= 3 else "***"
    return digits[:3] + "***" + digits[-3:]


async def send_response(phone_number: str, response: dict):
    """Send the appropriate message type based on the response content."""
    text = response.get("text", "")
    buttons = response.get("buttons")
    list_opts = response.get("list")

    logger.info(f"send_response a {_mask_phone(phone_number)}: text={text[:40]}...")

    if list_opts:
        result = await send_list_message(
            phone_number, text, list_opts["button"], list_opts["options"]
        )
    elif buttons:
        result = await send_reply_buttons(phone_number, text, buttons)
    else:
        result = await send_text_message(phone_number, text)

    status = result.get("error", {}).get("code", "200/OK")
    logger.info(f"Envio WhatsApp a {_mask_phone(phone_number)}: status={status}")
    return result


@router.get("/webhook")
async def verify_webhook(request: Request):
    params = dict(request.query_params)
    logger.info(f"Webhook GET: {params}")
    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == settings.whatsapp_verify_token
    ):
        challenge = int(params.get("hub.challenge", 0))
        logger.info(f"Webhook verificado OK, challenge={challenge}")
        return challenge
    logger.warning("Webhook verification failed")
    return {"error": "Verification failed"}


@router.post("/webhook")
async def receive_message(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.json()
    object_type = body.get("object", "unknown")
    logger.info(f"Webhook POST recibido: object={object_type}")

    try:
        entry = body["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]

        if "messages" not in value:
            logger.info("No hay mensajes en el payload, es un evento de status")
            return {"status": "ok"}

        message = value["messages"][0]
        phone_number = message["from"]
        msg_type = message["type"]
        wa_message_id = message["id"]
        masked_phone = _mask_phone(phone_number)

        logger.info(f"Mensaje de {masked_phone}, tipo: {msg_type}, id={wa_message_id}")

        # Idempotencia: no procesar el mismo mensaje de WhatsApp dos veces
        if await was_message_processed(db, wa_message_id):
            logger.info(f"Mensaje {wa_message_id} ya fue procesado")
            return {"status": "ok"}

        if msg_type == "text":
            text = message["text"]["body"]
            logger.info(f"Texto recibido de {masked_phone}")

            if text.strip().upper().startswith("REPORTE_EQ:"):
                response = await _handle_qr(db, phone_number, text)
            else:
                response = await process_message(db, phone_number, text)

            logger.info(f"Respuesta enviada a {masked_phone}: {response.get('text', '')[:80]}...")
            if response:
                await send_response(phone_number, response)

        elif msg_type == "interactive":
            interactive = message["interactive"]
            inter_type = interactive["type"]

            if inter_type == "button_reply":
                button_id = interactive["button_reply"]["id"]
                button_title = interactive["button_reply"]["title"]
                logger.info(f"Button tap de {masked_phone}: {button_id}")
                response = await process_message(db, phone_number, button_id)
                logger.info(f"Respuesta enviada a {masked_phone}: {response.get('text', '')[:80]}...")
                if response:
                    await send_response(phone_number, response)

            elif inter_type == "list_reply":
                list_id = interactive["list_reply"]["id"]
                list_title = interactive["list_reply"]["title"]
                logger.info(f"List select de {masked_phone}: {list_id}")
                response = await process_message(db, phone_number, list_id)
                logger.info(f"Respuesta enviada a {masked_phone}: {response.get('text', '')[:80]}...")
                if response:
                    await send_response(phone_number, response)

        elif msg_type == "image":
            response = await _handle_image(db, phone_number, message["image"]["id"])
            if response:
                await send_response(phone_number, response)

        # Marcar como procesado solo si todo el flujo (incluido el envío) terminó
        await mark_message_processed(db, wa_message_id, phone_number, msg_type)
        await db.commit()

    except Exception as e:
        await db.rollback()
        logger.error(f"Error procesando webhook: {type(e).__name__}: {e}", exc_info=True)

    return {"status": "ok"}


async def _handle_qr(db: AsyncSession, phone_number: str, text: str) -> dict:
    """Procesa un mensaje con formato REPORTE_EQ:<referencia>."""
    parts = text.split(":", 1)
    public_id = parts[1].strip() if len(parts) > 1 else ""

    details = await get_equipment_assignment_details(db, public_id)

    user = await get_or_create_user(db, phone_number)

    temp_data = {}
    if user.full_name:
        temp_data["user_name"] = user.full_name
        temp_data["user_role"] = user.position or ""

    equipment_id = None
    if details:
        equipment_id = details["equipment_id"]
        temp_data["equipment_name"] = details["equipment_name"]
        if details.get("service_name"):
            temp_data["service_id"] = details.get("service_id")
            temp_data["service_area"] = details["service_name"]
        if details.get("location_name"):
            temp_data["location_id"] = details.get("location_id")
            temp_data["equipment_location"] = details["location_name"]

        assignment_parts = []
        if details.get("service_name"):
            assignment_parts.append(f"Servicio: {details['service_name']}")
        if details.get("location_name"):
            assignment_parts.append(f"Ubicación: {details['location_name']}")
        if assignment_parts:
            temp_data["qr_equipment_summary"] = (
                f"Equipo identificado: *{details['equipment_name']}* ({', '.join(assignment_parts)})."
            )
        else:
            temp_data["qr_equipment_summary"] = (
                f"Equipo identificado: *{details['equipment_name']}*, pero no tiene servicio ni ubicación asignados."
            )

    # Determinar el primer estado que falte por preguntar
    if not user.full_name:
        initial_state = "WAITING_REGISTER_NAME"
    elif not temp_data.get("service_area"):
        initial_state = "WAITING_SERVICE_AREA"
    elif not temp_data.get("equipment_location"):
        initial_state = "WAITING_LOCATION"
    else:
        initial_state = "WAITING_DESCRIPTION"

    session = await create_session(
        db,
        whatsapp_number=phone_number,
        current_state=initial_state,
        identification_source="qr",
        equipment_id=equipment_id,
        temporary_data=temp_data,
        app_user_id=user.id,
    )

    handler = STATES.get(initial_state)
    base_welcome = handler.get_welcome_message(temp_data)

    if details and not user.full_name:
        # Para nuevos reportantes, empezar con el registro; el contexto QR
        # se mostrará cuando el flujo llegue a la descripción.
        welcome_text = base_welcome
    elif details and initial_state == "WAITING_DESCRIPTION":
        # WaitingDescriptionState incluye el contexto QR en su bienvenida.
        welcome_text = base_welcome
    elif details:
        welcome_text = f"{temp_data['qr_equipment_summary']}\n\n{base_welcome}"
    else:
        welcome_text = (
            "No se encontró un equipo con esa referencia. Continuaremos sin equipo.\n\n"
            f"{base_welcome}"
        )

    return {
        "text": welcome_text,
        "buttons": handler.get_buttons(temp_data),
        "list": handler.get_list_options(temp_data),
    }


async def _handle_image(db: AsyncSession, phone_number: str, media_id: str) -> dict | None:
    """Descarga la foto, la guarda en Storage y avanza en el flujo."""
    from services.session_service import get_active_session, update_session_data

    session = await get_active_session(db, phone_number)
    if not session:
        return {
            "text": "No tiene un reporte activo. Envíe *reportar* para iniciar uno.",
            "buttons": None,
            "list": None,
        }

    if session.current_state != "WAITING_PHOTO":
        return {
            "text": (
                "Aún no es el momento de enviar la fotografía. "
                "Responda la pregunta actual o escriba *continuar* para verla."
            ),
            "buttons": None,
            "list": None,
        }

    image_bytes = await download_media(media_id)
    filename = f"{uuid.uuid4()}.jpg"
    photo_url = await upload_photo(image_bytes, filename)

    temp_data = dict(session.temporary_data or {})
    temp_data["photo_url"] = photo_url
    temp_data["photo_received"] = True
    await update_session_data(db, session, temporary_data=temp_data)

    response = await process_message(db, phone_number, "__PHOTO_RECEIVED__")
    return response
