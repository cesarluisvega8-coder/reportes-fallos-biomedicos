import gspread
from google.oauth2.service_account import Credentials
from core.config import settings

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADERS = [
    "ID Ticket", "Estado", "Fecha Creacion", "Reportante", "Equipo",
    "Servicio", "Ubicacion", "Descripcion", "Foto", "Estado equipo",
    "Marca", "Modelo", "No. Serie", "No. Inventario", "Impacto",
    "Prioridad", "Incidencia Paciente", "Incidencia Personal", "Responsable",
    "Fecha Cierre", "Tiempo Respuesta (horas)",
]

EDITABLE_COLUMNS = {
    "B": "status",
    "J": "operational_status",
    "K": "brand",
    "L": "model",
    "M": "serial_number",
    "N": "inventory_number",
    "O": "clinical_impact",
    "P": "priority",
    "S": "assigned_to",
}


def get_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(
        settings.google_sheets_credentials_file,
        scopes=SCOPES,
    )
    return gspread.authorize(creds)


def get_worksheet():
    client = get_client()
    spreadsheet = client.open_by_key(settings.google_sheets_spreadsheet_id)
    return spreadsheet.sheet1


def ensure_headers():
    ws = get_worksheet()
    existing = ws.row_values(1)
    if existing != HEADERS:
        ws.clear()
        ws.append_row(HEADERS)


def _format_datetime(dt) -> str:
    if dt is None:
        return ""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _format_response_time(hours) -> str:
    if hours is None:
        return ""
    if hours < 1:
        minutes = round(hours * 60)
        return f"{minutes} min"
    h = int(hours)
    m = round((hours - h) * 60)
    if m == 0:
        return f"{h}h"
    return f"{h}h {m}min"


def add_ticket_row(ticket, user_name: str) -> int:
    ws = get_worksheet()
    row = [
        ticket.id,
        ticket.status,
        _format_datetime(ticket.created_at),
        user_name,
        ticket.equipment_name,
        ticket.service_area,
        ticket.equipment_location,
        ticket.description,
        ticket.photo_url or "",
        ticket.operational_status,
        ticket.brand or "",
        ticket.model or "",
        ticket.serial_number or "",
        ticket.inventory_number or "",
        ticket.clinical_impact,
        ticket.priority or "",
        "Si" if ticket.patient_incident == "si" else "No",
        "Si" if ticket.staff_incident == "si" else "No",
        ticket.assigned_to or "",
        _format_datetime(ticket.closed_at),
        _format_response_time(ticket.response_time),
    ]
    ws.append_row(row, value_input_option="USER_ENTERED")
    return ws.row_count


def find_ticket_row(ticket_id: str) -> int | None:
    ws = get_worksheet()
    try:
        col_a = ws.col_values(1)
        for idx, val in enumerate(col_a, start=1):
            if val == ticket_id:
                return idx
    except gspread.exceptions.APIError:
        return None
    return None


def get_all_rows() -> list[dict]:
    ws = get_worksheet()
    records = ws.get_all_records()
    return records


def update_ticket_row(ticket_id: str, updates: dict):
    ws = get_worksheet()
    row_num = find_ticket_row(ticket_id)
    if not row_num:
        return

    col_letter_map = {v: k for k, v in EDITABLE_COLUMNS.items()}
    for field, value in updates.items():
        col_letter = col_letter_map.get(field)
        if col_letter:
            cell = f"{col_letter}{row_num}"
            ws.update(cell, [[value]], value_input_option="USER_ENTERED")


def sync_from_sheet() -> list[dict]:
    ws = get_worksheet()
    records = ws.get_all_records()
    changes = []
    for record in records:
        ticket_id = record.get("ID Ticket", "").strip()
        if not ticket_id:
            continue

        change = {"ticket_id": ticket_id}
        has_change = False

        for col_letter, field in EDITABLE_COLUMNS.items():
            sheet_value = record.get(HEADERS[ord(col_letter) - ord("A")], "")
            if sheet_value == "":
                continue

            if field == "status":
                change["status"] = str(sheet_value).strip()
                has_change = True
            elif field == "assigned_to":
                change["assigned_to"] = str(sheet_value).strip()
                has_change = True
            elif field == "brand":
                change["brand"] = str(sheet_value).strip()
                has_change = True
            elif field == "model":
                change["model"] = str(sheet_value).strip()
                has_change = True
            elif field == "serial_number":
                change["serial_number"] = str(sheet_value).strip()
                has_change = True
            elif field == "inventory_number":
                change["inventory_number"] = str(sheet_value).strip()
                has_change = True
            elif field == "clinical_impact":
                try:
                    change["clinical_impact"] = int(sheet_value)
                    has_change = True
                except (ValueError, TypeError):
                    pass
            elif field == "priority":
                try:
                    change["priority"] = int(sheet_value)
                    has_change = True
                except (ValueError, TypeError):
                    pass
            elif field == "operational_status":
                change["operational_status"] = str(sheet_value).strip()
                has_change = True

        if has_change:
            changes.append(change)

    return changes
