from fastapi import APIRouter

from core.config import settings

router = APIRouter(tags=["config"])


@router.get("/api/config", summary="Configuracion publica del frontend")
async def public_config():
    """Expone solo la configuracion no secreta que necesita el frontend."""
    return {
        "supabase_url": settings.supabase_url,
        "supabase_anon_key": settings.supabase_anon_key,
    }
