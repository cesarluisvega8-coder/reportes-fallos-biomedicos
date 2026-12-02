import sys
import asyncio
import logging
import os
import signal

# Forzar UTF-8 en la salida estándar de Windows para que los logs y mensajes
# con tildes se muestren correctamente.
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler("server.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

PID_FILE = "server.pid"


def cleanup_old_processes():
    """Mata procesos viejos de Python que estén usando el puerto 8000."""
    import subprocess

    current_pid = os.getpid()
    logger.info(f"PID actual: {current_pid}")

    # Leer PID guardado y matar si sigue vivo
    if os.path.exists(PID_FILE):
        with open(PID_FILE, "r") as f:
            old_pid = int(f.read().strip())
        if old_pid != current_pid:
            try:
                os.kill(old_pid, 0)
                logger.warning(f"Mataron proceso viejo PID {old_pid}")
                os.kill(old_pid, signal.SIGTERM)
            except OSError:
                pass
        os.remove(PID_FILE)

    # Buscar procesos python en puerto 8000 y matar los que no somos nosotros
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.splitlines():
            if ":8000" in line and "LISTENING" in line:
                parts = line.split()
                pid = int(parts[-1])
                if pid != current_pid:
                    logger.warning(
                        f"Mataron proceso PID {pid} que ocupaba puerto 8000"
                    )
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except OSError:
                        pass
    except Exception as e:
        logger.error(f"Error limpiando procesos: {e}")

    # Guardar nuestro PID
    with open(PID_FILE, "w") as f:
        f.write(str(current_pid))
    logger.info(f"PID {current_pid} guardado en {PID_FILE}")


cleanup_old_processes()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

from routes.webhook import router as webhook_router
from routes.tickets import router as tickets_router
from routes.equipment import router as equipment_router
from routes.equipment_file import router as equipment_file_router
from routes.equipment_types import router as equipment_types_router
from routes.headquarters import router as headquarters_router
from routes.services import router as services_router
from routes.locations import router as locations_router
from routes.dashboard import router as dashboard_router
from routes.staff_profiles import router as staff_profiles_router
from routes.config import router as config_router
from routes.health import router as health_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # Limpiar PID file al cerrar
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)


app = FastAPI(
    title="Sistema de Gestión de Incidencias Biomédicas",
    description="API para reporte de fallas en equipos biomédicas via WhatsApp",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(webhook_router)
app.include_router(tickets_router)
app.include_router(equipment_router)
app.include_router(equipment_file_router)
app.include_router(equipment_types_router)
app.include_router(headquarters_router)
app.include_router(services_router)
app.include_router(locations_router)
app.include_router(dashboard_router)
app.include_router(staff_profiles_router)
app.include_router(config_router)
app.include_router(health_router)

# Servir frontend estatico desde /static y root
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return FileResponse("static/index.html")
