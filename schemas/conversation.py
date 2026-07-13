from pydantic import BaseModel
from datetime import datetime


class ConversationStateCreate(BaseModel):
    phone_number: str
    current_state: str = "IDLE"
    collected_data: str | None = None


class ConversationStateUpdate(BaseModel):
    current_state: str | None = None
    collected_data: str | None = None


class ConversationStateResponse(BaseModel):
    id: str
    phone_number: str
    current_state: str
    collected_data: str | None
    updated_at: datetime | None

    class Config:
        from_attributes = True
