from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.config import settings
from services.whatsapp import send_text_message, download_media
from services.conversation_engine import process_message
from services.storage_service import upload_photo
import uuid

router = APIRouter()


@router.get("/webhook")
async def verify_webhook(request: Request):
    params = dict(request.query_params)
    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == settings.whatsapp_verify_token
    ):
        return int(params.get("hub.challenge", 0))
    return {"error": "Verification failed"}


@router.post("/webhook")
async def receive_message(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.json()

    try:
        entry = body["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]

        if "messages" not in value:
            return {"status": "ok"}

        message = value["messages"][0]
        phone_number = message["from"]
        msg_type = message["type"]

        if msg_type == "text":
            text = message["text"]["body"]
            response = await process_message(db, phone_number, text)

            if response:
                await send_text_message(phone_number, response)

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
                    await send_text_message(phone_number, response)

    except (KeyError, IndexError):
        pass

    return {"status": "ok"}
