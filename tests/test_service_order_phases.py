from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from services import equipment_file_service
from schemas.service_order_phase import ServiceOrderPhaseCreate
from pydantic import ValidationError


def test_changing_phase_preserves_previous_interval():
    started_at = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)
    changed_at = started_at + timedelta(hours=2)
    previous = SimpleNamespace(name="En diagnóstico", started_at=started_at, ended_at=None)
    order = SimpleNamespace(id="os-1", status="in_progress")

    new_phase = equipment_file_service.advance_phase(
        order, previous, "Esperando repuesto", changed_at, "staff-1"
    )

    assert previous.started_at == started_at
    assert previous.ended_at == changed_at
    assert new_phase.service_order_id == "os-1"
    assert new_phase.name == "Esperando repuesto"
    assert new_phase.started_at == changed_at
    assert new_phase.ended_at is None
    assert new_phase.changed_by == "staff-1"


def test_guided_transition_rejects_stale_active_phase_without_closing_newer_one():
    active = SimpleNamespace(id="newer-phase", started_at=datetime.now(timezone.utc), ended_at=None)
    order = SimpleNamespace(id="os-1", status="in_progress")
    with pytest.raises(ValueError, match="cambió"):
        equipment_file_service.advance_phase(
            order, active, "Pendiente de aprobación", datetime.now(timezone.utc),
            "staff-1", expected_current_phase_id="previous-phase",
        )
    assert active.ended_at is None


def test_guided_transition_closes_expected_phase_and_starts_next_at_same_time():
    at = datetime.now(timezone.utc)
    active = SimpleNamespace(id="current", started_at=at, ended_at=None)
    order = SimpleNamespace(id="os-1", status="in_progress")
    next_phase = equipment_file_service.advance_phase(
        order, active, "Pendiente de repuesto", at + timedelta(hours=1),
        "staff-1", expected_current_phase_id="current",
    )
    assert active.ended_at == next_phase.started_at


@pytest.mark.parametrize("status", ["pending", "completed", "cancelled"])
def test_phase_cannot_begin_outside_active_order(status):
    previous = SimpleNamespace(ended_at=None)
    order = SimpleNamespace(id="os-1", status=status)

    with pytest.raises(ValueError):
        equipment_file_service.advance_phase(
            order, previous, "En intervención", datetime.now(timezone.utc), "staff-1"
        )

    assert previous.ended_at is None


def test_closing_order_ends_active_phase_at_completion_time():
    phase = SimpleNamespace(ended_at=None)
    at = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)
    equipment_file_service.end_active_phase(phase, at)
    assert phase.ended_at == at


def test_phase_can_end_without_starting_another():
    phase = SimpleNamespace(ended_at=None)
    at = datetime(2026, 11, 16, 13, 0, tzinfo=timezone.utc)
    equipment_file_service.end_active_phase(phase, at)
    assert phase.ended_at == at


def test_completed_order_is_read_only():
    with pytest.raises(ValueError):
        equipment_file_service.ensure_order_mutable(SimpleNamespace(status="completed"))


def test_phase_history_can_be_corrected_without_changing_timestamps():
    at = datetime(2026, 11, 16, 10, tzinfo=timezone.utc)
    phase = SimpleNamespace(name="En diagnóstico", notes=None, started_at=at, ended_at=at)
    equipment_file_service.correct_phase(
        SimpleNamespace(status="in_progress"), phase, "Pendiente de pruebas", "Se verificó"
    )
    assert phase.name == "Pendiente de pruebas"
    assert phase.notes == "Se verificó"
    assert phase.started_at == phase.ended_at == at


def test_closed_order_phase_history_is_not_editable():
    phase = SimpleNamespace(name="En diagnóstico", notes=None)
    with pytest.raises(ValueError):
        equipment_file_service.correct_phase(
            SimpleNamespace(status="completed"), phase, "Otro", "Cambio"
        )
    assert phase.name == "En diagnóstico"


def test_phase_name_cannot_be_only_whitespace():
    with pytest.raises(ValidationError):
        ServiceOrderPhaseCreate(name="   ")


def test_running_order_cannot_restart_and_reset_its_timer():
    with pytest.raises(ValueError):
        equipment_file_service.ensure_order_can_start(
            SimpleNamespace(status="in_progress")
        )
