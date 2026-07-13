from fastapi import APIRouter

router = APIRouter()


@router.get("/health", summary="Health check", description="Verifica que el servicio esté activo")
async def health_check():
    """Endpoint de verificación de salud del servicio."""
    return {"status": "healthy"}
