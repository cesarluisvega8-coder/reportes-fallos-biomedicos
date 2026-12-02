from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from schemas.maintenance_plan import MaintenancePlanTemplateCreate, MaintenancePlanTemplateResponse
from schemas.service_order import ServiceOrderTaskUpdate
from services.preventive_plan_service import choose_template, snapshot_tasks, next_due, apply_task_result, should_replace_plan


def template(name, type_id, service_id=None, active=True):
    return SimpleNamespace(id=name, equipment_type_id=type_id, service_id=service_id, is_active=active)


def test_service_variant_takes_precedence_without_matching_another_service():
    plans = [template("base", "monitor"), template("uci", "monitor", "uci")]
    assert choose_template(plans, "monitor", "uci").id == "uci"
    assert choose_template(plans, "monitor", "urgencias") is None
    assert choose_template(plans, "bomba", "uci") is None


def test_inactive_variant_falls_back_to_active_general_template():
    plans = [template("base", "monitor"), template("uci", "monitor", "uci", False)]
    assert choose_template(plans, "monitor", "uci") is None


def test_snapshot_copies_measurement_definition_without_result_or_observations():
    tasks = [
        SimpleNamespace(description="Medir SpO₂", task_kind="measurement", unit="%", source_reference="PT-GBIO-09 p.3", order_index=0),
        SimpleNamespace(description="Revisar cable", task_kind="verification", unit=None, source_reference=None, order_index=1),
    ]
    copied = snapshot_tasks("os-1", tasks)
    assert [(t.description, t.task_kind, t.unit, t.result, t.measured_value, t.notes)
            for t in copied] == [
                ("Medir SpO₂", "measurement", "%", None, None, None),
                ("Revisar cable", "verification", None, None, None, None),
            ]
    tasks[0].description = "Texto modificado"
    assert copied[0].description == "Medir SpO₂"


def test_template_rejects_measurement_without_unit_and_duplicate_type_tasks():
    with pytest.raises(ValidationError):
        MaintenancePlanTemplateCreate(
            name="Monitor", equipment_type_id="monitor",
            tasks=[{"description": "Medir SpO₂", "task_kind": "measurement"}],
        )
    with pytest.raises(ValidationError):
        MaintenancePlanTemplateCreate(
            name="Monitor", equipment_type_id="monitor", tasks=[],
        )


def test_measurement_can_be_saved_without_automatic_approval():
    data = ServiceOrderTaskUpdate(measured_value="97.4", notes="Simulador")
    assert data.result is None
    assert data.measured_value == "97.4"
    with pytest.raises(ValidationError):
        ServiceOrderTaskUpdate(result="approved")


def test_six_month_recurrence_clamps_month_end():
    assert next_due(date(2026, 8, 31)) == date(2027, 2, 28)


def test_legacy_template_remains_readable_without_equipment_type():
    from datetime import datetime, timezone
    old = MaintenancePlanTemplateResponse.model_validate({
        "id": "old", "name": "Plan anterior", "equipment_type_id": None,
        "default_frequency_months": 1, "tasks": [],
        "created_at": datetime.now(timezone.utc),
    })
    assert old.equipment_type_id is None
    assert old.default_frequency_months == 1


def test_unmatched_legacy_assignment_is_preserved_until_a_new_template_matches():
    legacy = SimpleNamespace(id="old", equipment_type_id=None)
    assert should_replace_plan(legacy, None) is False
    assert should_replace_plan(legacy, template("new", "monitor")) is True
    assert should_replace_plan(template("managed", "monitor"), None) is True


def test_measurement_saves_value_without_assigning_a_result():
    task = SimpleNamespace(task_kind="measurement", result=None, measured_value=None,
                           notes=None, is_completed=False, completed_at=None, completed_by=None)
    apply_task_result(task, ServiceOrderTaskUpdate(measured_value="97.4", notes="Con simulador"), "staff-1")
    assert task.measured_value == "97.4"
    assert task.result is None
    assert task.notes == "Con simulador"
    assert task.is_completed is True


def test_verification_rejects_value_and_measurement_requires_value_when_passing():
    verification = SimpleNamespace(task_kind="verification", result=None, measured_value=None,
                                   notes=None, is_completed=False, completed_at=None, completed_by=None)
    with pytest.raises(ValueError, match="verificación"):
        apply_task_result(verification, ServiceOrderTaskUpdate(measured_value="20"), "staff-1")
    measurement = SimpleNamespace(task_kind="measurement", result=None, measured_value=None,
                                  notes=None, is_completed=False, completed_at=None, completed_by=None)
    with pytest.raises(ValueError, match="valor"):
        apply_task_result(measurement, ServiceOrderTaskUpdate(result="pass"), "staff-1")
