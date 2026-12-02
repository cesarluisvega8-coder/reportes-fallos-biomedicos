import re
from urllib.parse import urlencode


_REPORT_MESSAGE = re.compile(
    r'quiero reportar el equipo\s+["“]?([\w-]+-[0-9]+)["”]?\.?',
    re.IGNORECASE,
)


def equipment_code_from_message(text: str) -> str | None:
    match = _REPORT_MESSAGE.fullmatch(text.strip())
    return match[1].upper() if match else None


def equipment_report_url(phone: str, code: str) -> str:
    phone = re.sub(r"[\s+()-]", "", phone)
    if not re.fullmatch(r"[1-9][0-9]{7,14}", phone):
        raise ValueError("Configure WHATSAPP_REPORT_NUMBER con el número internacional de reportes.")
    query = urlencode({"text": f'Quiero reportar el equipo "{code}"'})
    return f"https://wa.me/{phone}?{query}"
