import pytest
from states.idle import IdleState
from states.ticket_flow import WaitingImpactState, WaitingOperationalStatusState


def test_idle_state_validate_si():
    state = IdleState()
    assert state.validate_response("SI", {}) is True
    assert state.validate_response("sí", {}) is True
    assert state.validate_response("NO", {}) is True
    assert state.validate_response("tal vez", {}) != True


def test_idle_next_state_si():
    state = IdleState()
    assert state.get_next_state({"response": "SI"}) == "REGISTER_NAME"
    assert state.get_next_state({"response": "NO"}) == "IDLE"


def test_impact_state_validate():
    state = WaitingImpactState()
    assert state.validate_response("1", {}) is True
    assert state.validate_response("5", {}) is True
    assert state.validate_response("6", {}) != True
    assert state.validate_response("abc", {}) != True


def test_operational_status_validate():
    state = WaitingOperationalStatusState()
    assert state.validate_response("1", {}) is True
    assert state.validate_response("4", {}) is True
    assert state.validate_response("5", {}) != True


def test_operational_status_process():
    state = WaitingOperationalStatusState()
    data = {}
    result = state.process_response("1", data)
    assert result["operational_status"] == "no_funciona"

    result = state.process_response("2", data)
    assert result["operational_status"] == "funciona_parcialmente"

    result = state.process_response("3", data)
    assert result["operational_status"] == "funcionamiento_intermitente"

    result = state.process_response("4", data)
    assert result["operational_status"] == "requiere_revision"
