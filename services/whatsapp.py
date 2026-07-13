import httpx
from core.config import settings

BASE_URL = f"https://graph.facebook.com/v18.0/{settings.whatsapp_phone_number_id}"


async def send_text_message(phone_number: str, message: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/messages",
            headers={
                "Authorization": f"Bearer {settings.whatsapp_token}",
                "Content-Type": "application/json",
            },
            json={
                "messaging_product": "whatsapp",
                "to": phone_number,
                "type": "text",
                "text": {"body": message},
            },
        )
        return response.json()


async def download_media(media_id: str) -> bytes:
    async with httpx.AsyncClient() as client:
        media_response = await client.get(
            f"https://graph.facebook.com/v18.0/{media_id}",
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        )
        media_url = media_response.json()["url"]

        file_response = await client.get(
            media_url,
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        )
        return file_response.content
