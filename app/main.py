from fastapi import FastAPI
from dotenv import load_dotenv

load_dotenv()

from routes.webhook import router as webhook_router
from routes.tickets import router as tickets_router
from routes.health import router as health_router

app = FastAPI(
    title="Sistema de Gestión de Incidencias Biomédicas",
    description="API para reporte de fallas en equipos biomédicos via WhatsApp",
    version="1.0.0",
)

app.include_router(webhook_router)
app.include_router(tickets_router)
app.include_router(health_router)


@app.get("/")
async def root():
    return {"message": "Sistema de Gestión de Incidencias Biomédicas - v1.0"}
