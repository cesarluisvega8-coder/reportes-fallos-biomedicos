import httpx
from core.config import settings

BASE_URL = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}"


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


async def send_reply_buttons(
    phone_number: str, message: str, buttons: list[dict]
) -> dict:
    """Send a message with up to 3 reply buttons.
    buttons: [{"id": "btn_id", "title": "Button Text"}, ...]
    """
    formatted_buttons = [
        {"type": "reply", "reply": {"id": b["id"], "title": b["title"]}}
        for b in buttons[:3]
    ]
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
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": message},
                    "action": {"buttons": formatted_buttons},
                },
            },
        )
        return response.json()


async def send_list_message(
    phone_number: str, message: str, button_text: str, options: list[dict]
) -> dict:
    """Send a list message with selectable options.
    options: [{"id": "opt_id", "title": "Option", "description": "Desc"}, ...]
    """
    rows = [
        {"id": o["id"], "title": o["title"][:24], "description": o.get("description", "")[:72]}
        for o in options[:10]
    ]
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
                "type": "interactive",
                "interactive": {
                    "type": "list",
                    "body": {"text": message},
                    "action": {
                        "button": button_text,
                        "sections": [{"title": "Opciones", "rows": rows}],
                    },
                },
            },
        )
        return response.json()


async def download_media(media_id: str) -> bytes:
    async with httpx.AsyncClient() as client:
        media_response = await client.get(
            f"https://graph.facebook.com/{settings.whatsapp_api_version}/{media_id}",
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        )
        media_response.raise_for_status()
        media_url = media_response.json()["url"]

        file_response = await client.get(
            media_url,
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        )
        file_response.raise_for_status()
        return file_response.content
