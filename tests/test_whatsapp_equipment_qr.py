from urllib.parse import parse_qs, urlsplit

import pytest

from services.whatsapp_equipment_qr import equipment_code_from_message, equipment_report_url


@pytest.mark.parametrize("text,code", [
    ('Quiero reportar el equipo "MSV-002"', "MSV-002"),
    ("  quiero reportar el equipo des-1234. ", "DES-1234"),
    ("La falla del equipo MSV-002 es intermitente", None),
    ("REPORTE_EQ:EQ-DEMO-001", None),
])
def test_only_the_equipment_report_message_extracts_a_natural_code(text, code):
    assert equipment_code_from_message(text) == code


def test_qr_message_contains_only_the_natural_code_and_round_trips():
    url = urlsplit(equipment_report_url("573001234567", "MSV-002"))
    assert (url.netloc, url.path) == ("wa.me", "/573001234567")
    message = parse_qs(url.query)["text"][0]
    assert message == 'Quiero reportar el equipo "MSV-002"'
    assert equipment_code_from_message(message) == "MSV-002"
