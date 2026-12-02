import re
from urllib.parse import quote

import httpx
from core.config import settings

MAX_ATTACHMENT_BYTES = 15 * 1024 * 1024


def whatsapp_photo_object_key(photo_url: str | None) -> str | None:
    if not photo_url:
        return None
    for access in ("authenticated", "public"):
        prefix = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{access}/{settings.supabase_storage_bucket}/"
        if photo_url.startswith(prefix):
            key = photo_url[len(prefix):]
            if re.fullmatch(r"[A-Za-z0-9_-]+\.(?:jpe?g|png)", key, re.IGNORECASE):
                return key
    return None


async def download_private_object(bucket: str, object_key: str) -> bytes:
    url = f"{settings.supabase_url}/storage/v1/object/authenticated/{quote(bucket, safe='')}/{quote(object_key)}"
    async with httpx.AsyncClient(timeout=30) as client:
        async with client.stream(
            "GET", url, headers={"Authorization": f"Bearer {settings.supabase_service_role_key}"}
        ) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                if len(data) + len(chunk) > MAX_ATTACHMENT_BYTES:
                    raise ValueError("El archivo supera el tamaño máximo de 15 MB")
                data.extend(chunk)
            return bytes(data)


async def upload_equipment_document(object_key: str, content: bytes) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{settings.supabase_url}/storage/v1/object/{settings.supabase_document_bucket}/{quote(object_key)}",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "Content-Type": "application/octet-stream",
                "x-upsert": "true",
            },
            content=content,
        )
        response.raise_for_status()


async def delete_equipment_document_object(object_key: str) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.request(
            "DELETE", f"{settings.supabase_url}/storage/v1/object/{settings.supabase_document_bucket}",
            headers={"Authorization": f"Bearer {settings.supabase_service_role_key}"},
            json={"prefixes": [object_key]},
        )
        response.raise_for_status()


async def upload_photo(file_bytes: bytes, filename: str) -> str:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.supabase_url}/storage/v1/object/{settings.supabase_storage_bucket}/{filename}",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "Content-Type": "image/jpeg",
            },
            content=file_bytes,
        )

        response.raise_for_status()
        return f"{settings.supabase_url}/storage/v1/object/authenticated/{settings.supabase_storage_bucket}/{filename}"
