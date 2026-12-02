import uuid
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from models.whatsapp_inbound_message import WhatsAppInboundMessage


async def claim_inbound_image(db: AsyncSession, message_id: str, phone_number: str) -> bool:
    """Reserva la foto antes de descargarla, incluso con entregas simultáneas de Meta."""
    claim = await db.scalar(
        insert(WhatsAppInboundMessage)
        .values(id=str(uuid.uuid4()), whatsapp_message_id=message_id,
                whatsapp_number=phone_number, message_type="image")
        .on_conflict_do_nothing(index_elements=[WhatsAppInboundMessage.whatsapp_message_id])
        .returning(WhatsAppInboundMessage.id)
    )
    await db.commit()
    return claim is not None


async def was_message_processed(db: AsyncSession, whatsapp_message_id: str) -> bool:
    """Indica si un mensaje de WhatsApp ya fue procesado."""
    result = await db.execute(
        select(WhatsAppInboundMessage).where(
            WhatsAppInboundMessage.whatsapp_message_id == whatsapp_message_id
        )
    )
    return result.scalar_one_or_none() is not None


async def mark_message_processed(
    db: AsyncSession, whatsapp_message_id: str, whatsapp_number: str, message_type: str
) -> WhatsAppInboundMessage:
    """Registra un mensaje como procesado para evitar duplicados. El commit es responsabilidad del llamador."""
    record = WhatsAppInboundMessage(
        id=str(uuid.uuid4()),
        whatsapp_message_id=whatsapp_message_id,
        whatsapp_number=whatsapp_number,
        message_type=message_type,
    )
    db.add(record)
    return record
