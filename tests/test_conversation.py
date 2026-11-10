import pytest
from states.idle import IdleState
from states.register import RegisterNameState, RegisterRoleState
from states.ticket_flow import (
    WaitingServiceAreaState,
    WaitingLocationState,
    WaitingEquipmentDescriptionState,
    WaitingDescriptionState,
    WaitingPhotoState,
    WaitingImpactState,
    WaitingOperationalStatusState,
    WaitingConfirmationState,
)


def test_idle_state_validate():
    state = IdleState()
    assert state.validate_response("SI", {}) is True
    assert state.validate_response("NO", {}) is True
    assert state.validate_response("tal vez", {}) is True  # Acepta cualquier respuesta


def test_idle_next_state():
    state = IdleState()
    assert state.get_next_state({"idle_response": "SI"}) == "WAITING_REGISTER_NAME"
    assert state.get_next_state({"idle_response": "NO"}) == "IDLE"


def test_register_name_validate():
    state = RegisterNameState()
    assert state.validate_response("Ana Pérez", {}) is True
    assert state.validate_response("AB", {}) != True


def test_register_role_validate():
    state = RegisterRoleState()
    assert state.validate_response("Enfermera", {}) is True
    assert state.validate_response("A", {}) != True


@pytest.mark.parametrize(
    ("data", "expected_state"),
    [
        (
            {"service_area": "Urgencias", "equipment_location": "Triage", "equipment_name": "Desfibrilador"},
            "WAITING_DESCRIPTION",
        ),
        (
            {"service_area": "Urgencias", "equipment_name": "Desfibrilador"},
            "WAITING_LOCATION",
        ),
        ({"equipment_name": "Desfibrilador"}, "WAITING_SERVICE_AREA"),
        ({}, "WAITING_SERVICE_AREA"),
    ],
)
def test_register_role_continues_at_first_missing_report_field(data, expected_state):
    state = RegisterRoleState()
    assert state.get_next_state(data) == expected_state


def test_service_area_validate():
    state = WaitingServiceAreaState()
    assert state.validate_response("Urgencias", {}) is True
    assert state.validate_response("X", {}) != True


def test_service_area_next_state():
    state = WaitingServiceAreaState()
    assert state.get_next_state({"service_area": "Urgencias"}) == "WAITING_LOCATION"


def test_service_area_skips_location_when_qr_already_provided_it():
    state = WaitingServiceAreaState()
    data = {
        "service_area": "Urgencias",
        "equipment_location": "Triage",
        "equipment_name": "Desfibrilador",
    }
    assert state.get_next_state(data) == "WAITING_DESCRIPTION"


def test_location_next_state_with_equipment():
    state = WaitingLocationState()
    assert state.get_next_state({"equipment_name": "Monitor"}) == "WAITING_DESCRIPTION"


def test_location_next_state_without_equipment():
    state = WaitingLocationState()
    assert state.get_next_state({}) == "WAITING_EQUIPMENT_DESCRIPTION"


def test_equipment_description_ignores_continuar():
    state = WaitingEquipmentDescriptionState()
    data = {"equipment_name": "Monitor"}
    result = state.process_response("continuar", data)
    assert result["equipment_name"] == "Monitor"


def test_equipment_description_overrides_name():
    state = WaitingEquipmentDescriptionState()
    data = {"equipment_name": "Monitor"}
    result = state.process_response("Bomba de infusión", data)
    assert result["equipment_name"] == "Bomba de infusión"


def test_description_validate():
    state = WaitingDescriptionState()
    assert state.validate_response("El equipo no enciende", {}) is True
    assert state.validate_response("fal", {}) != True


def test_description_welcome_includes_qr_equipment_context():
    state = WaitingDescriptionState()
    context = "Equipo identificado: *Desfibrilador Demo* (Servicio: Urgencias Demo, Ubicación: Triage Demo)."

    result = state.get_welcome_message({"qr_equipment_summary": context})

    assert result == (
        "Equipo identificado: *Desfibrilador Demo* (Servicio: Urgencias Demo, Ubicación: Triage Demo)."
        "\n\nDescriba brevemente la falla que presenta el equipo."
    )


def test_new_reporter_name_prompt_does_not_precede_with_qr_equipment_context():
    state = RegisterNameState()

    result = state.get_welcome_message({
        "qr_equipment_summary": "Equipo identificado: *Desfibrilador Demo*."
    })

    assert "nombre completo" in result.lower()
    assert "equipo identificado" not in result.lower()


def test_photo_validate_requires_image():
    state = WaitingPhotoState()
    assert state.validate_response("cualquier cosa", {}) != True
    assert state.validate_response("cualquier cosa", {"photo_received": True}) is True


def test_impact_state_validate():
    state = WaitingImpactState()
    assert state.validate_response("1", {}) is True
    assert state.validate_response("5", {}) is True
    assert state.validate_response("6", {}) != True
    assert state.validate_response("abc", {}) != True


def test_impact_state_process():
    state = WaitingImpactState()
    data = state.process_response("3", {})
    assert data["clinical_impact"] == 3


def test_operational_status_validate():
    state = WaitingOperationalStatusState()
    assert state.validate_response("1", {}) is True
    assert state.validate_response("4", {}) is True
    assert state.validate_response("5", {}) != True


def test_operational_status_process():
    state = WaitingOperationalStatusState()
    data = state.process_response("2", {})
    assert data["operational_status"] == "funciona_parcialmente"


def test_confirmation_confirm():
    state = WaitingConfirmationState()
    data = state.process_response("SI", {})
    assert data["confirmed"] is True
    assert state.get_next_state(data) == "REPORT_CREATED"


def test_confirmation_cancel():
    state = WaitingConfirmationState()
    data = state.process_response("NO", {})
    assert data["confirmed"] is False
    assert state.get_next_state(data) == "IDLE"
