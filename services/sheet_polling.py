import asyncio
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import async_session
from models.ticket import Ticket
from services.ticket_service import update_ticket
from schemas.ticket import TicketUpdate

logger = logging.getLogger(__name__)


async def poll_sheet_changes():
    while True:
        try:
            from services.google_sheets_service import sync_from_sheet
            changes = sync_from_sheet()

            if changes:
                async with async_session() as db:
                    for change in changes:
                        ticket_id = change.pop("ticket_id")
                        result = await db.execute(
                            select(Ticket).where(Ticket.id == ticket_id)
                        )
                        ticket = result.scalar_one_or_none()

                        if not ticket:
                            continue

                        update_data = {}
                        for field, value in change.items():
                            current_value = getattr(ticket, field, None)
                            if field == "status" and current_value != value:
                                update_data["status"] = value
                            elif field == "assigned_to" and current_value != value:
                                update_data["assigned_to"] = value
                            elif field == "brand" and current_value != value:
                                update_data["brand"] = value
                            elif field == "model" and current_value != value:
                                update_data["model"] = value
                            elif field == "serial_number" and current_value != value:
                                update_data["serial_number"] = value
                            elif field == "inventory_number" and current_value != value:
                                update_data["inventory_number"] = value
                            elif field == "clinical_impact" and current_value != value:
                                update_data["clinical_impact"] = value
                            elif field == "priority" and current_value != value:
                                update_data["priority"] = value
                            elif field == "operational_status" and current_value != value:
                                update_data["operational_status"] = value

                        if update_data:
                            await update_ticket(db, ticket_id, TicketUpdate(**update_data))
                            logger.info(f"Ticket {ticket_id} actualizado desde Sheets: {update_data}")

        except Exception as e:
            logger.error(f"Error en polling de Sheets: {e}")

        await asyncio.sleep(10)
