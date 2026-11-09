import uuid
import json
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.report_session import ReportSession


async def get_active_session(db: AsyncSession, whatsapp_number: str) -> ReportSession | None:
    """Devuelve la sesión activa del número, o None si no hay ninguna."""
    result = await db.execute(
        select(ReportSession)
        .where(ReportSession.whatsapp_number == whatsapp_number)
        .where(ReportSession.session_status == "active")
    )
    return result.scalar_one_or_none()


async def create_session(
    db: AsyncSession,
    whatsapp_number: str,
    current_state: str = "IDLE",
    identification_source: str = "none",
    equipment_id: str | None = None,
    temporary_data: dict | None = None,
    app_user_id: str | None = None,
) -> ReportSession:
    """Crea una nueva sesión activa. Cualquier otra sesión del mismo número queda como cancelada."""
    await cancel_active_sessions(db, whatsapp_number)

    session = ReportSession(
        id=str(uuid.uuid4()),
        whatsapp_number=whatsapp_number,
        app_user_id=app_user_id,
        current_state=current_state,
        identification_source=identification_source,
        equipment_id=equipment_id,
        temporary_data=temporary_data or {},
        session_status="active",
        last_activity_at=datetime.now(timezone.utc),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def cancel_active_sessions(db: AsyncSession, whatsapp_number: str) -> None:
    """Marca todas las sesiones activas del número como canceladas."""
    result = await db.execute(
        select(ReportSession)
        .where(ReportSession.whatsapp_number == whatsapp_number)
        .where(ReportSession.session_status == "active")
    )
    for session in result.scalars().all():
        session.session_status = "cancelled"
    await db.commit()


async def complete_session(session: ReportSession) -> None:
    """Marca la sesión como completada y limpia los datos temporales."""
    session.session_status = "completed"
    session.temporary_data = {}
    session.current_state = "IDLE"


async def update_session_data(
    db: AsyncSession,
    session: ReportSession,
    state: str | None = None,
    temporary_data: dict | None = None,
) -> None:
    """Actualiza el estado y/o datos temporales de la sesión."""
    if state:
        session.current_state = state
    if temporary_data is not None:
        session.temporary_data = temporary_data
    session.last_activity_at = datetime.now(timezone.utc)
    await db.commit()
