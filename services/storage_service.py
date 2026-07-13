import httpx
from core.config import settings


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

        if response.status_code == 200:
            return f"{settings.supabase_url}/storage/v1/object/public/{settings.supabase_storage_bucket}/{filename}"
        raise Exception(f"Error uploading photo: {response.text}")
