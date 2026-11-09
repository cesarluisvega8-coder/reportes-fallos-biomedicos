from pydantic import BaseModel
from datetime import datetime


class ReportSessionCreate(BaseModel):
    whatsapp_number: str
    current_state: str = "IDLE"
    identification_source: str = "none"
    equipment_id: str | None = None
    temporary_data: dict | None = None


class ReportSessionUpdate(BaseModel):
    current_state: str | None = None
    identification_source: str | None = None
    equipment_id: str | None = None
    temporary_data: dict | None = None
    session_status: str | None = None


class ReportSessionResponse(BaseModel):
    id: str
    whatsapp_number: str
    app_user_id: str | None
    current_state: str
    identification_source: str
    equipment_id: str | None
    temporary_data: dict | None
    session_status: str
    last_activity_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True
