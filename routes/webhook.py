from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import logging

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
import uuid

router = APIRouter()


async def send_response(phone_number: str, response: dict):
    """Send the appropriate message type based on the response content."""
    text = response.get("text", "")
    buttons = response.get("buttons")
    list_opts = response.get("list")

    logger.info(f"send_response - text: {text[:50]}..., buttons: {buttons}, list: {list_opts}")

    if list_opts:
        result = await send_list_message(
            phone_number, text, list_opts["button"], list_opts["options"]
        )
    elif buttons:
        result = await send_reply_buttons(phone_number, text, buttons)
    else:
        result = await send_text_message(phone_number, text)

    logger.info(f"Envio WhatsApp: {result}")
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
    logger.info(f"Webhook POST recibido: {body}")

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
        logger.info(f"Mensaje de {phone_number}, tipo: {msg_type}")

        if msg_type == "text":
            text = message["text"]["body"]
            logger.info(f"Texto: {text}")
            response = await process_message(db, phone_number, text)
            logger.info(f"Respuesta del bot: {response.get('text', '')[:100]}")
            if response:
                await send_response(phone_number, response)

        elif msg_type == "interactive":
            interactive = message["interactive"]
            inter_type = interactive["type"]

            if inter_type == "button_reply":
                button_id = interactive["button_reply"]["id"]
                button_title = interactive["button_reply"]["title"]
                logger.info(f"Button tap: {button_id} ({button_title})")
                response = await process_message(db, phone_number, button_id)
                logger.info(f"Respuesta del bot: {response.get('text', '')[:100]}")
                if response:
                    await send_response(phone_number, response)

            elif inter_type == "list_reply":
                list_id = interactive["list_reply"]["id"]
                list_title = interactive["list_reply"]["title"]
                logger.info(f"List select: {list_id} ({list_title})")
                response = await process_message(db, phone_number, list_id)
                logger.info(f"Respuesta del bot: {response.get('text', '')[:100]}")
                if response:
                    await send_response(phone_number, response)

        elif msg_type == "image":
            media_id = message["image"]["id"]
            image_bytes = await download_media(media_id)
            filename = f"{uuid.uuid4()}.jpg"
            photo_url = await upload_photo(image_bytes, filename)

            from models.conversation import ConversationState
            from sqlalchemy import select
            import json

            result = await db.execute(
                select(ConversationState).where(
                    ConversationState.phone_number == phone_number
                )
            )
            state = result.scalar_one_or_none()

            if state:
                data = json.loads(state.collected_data) if state.collected_data else {}
                data["photo_url"] = photo_url
                data["photo_received"] = True
                state.collected_data = json.dumps(data)
                await db.commit()

                response = await process_message(db, phone_number, "Foto recibida")
                if response:
                    await send_response(phone_number, response)

    except Exception as e:
        logger.error(f"Error procesando webhook: {type(e).__name__}: {e}", exc_info=True)

    return {"status": "ok"}
