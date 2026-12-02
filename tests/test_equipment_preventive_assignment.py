from types import SimpleNamespace
from unittest.mock import AsyncMock
from datetime import date, datetime, timezone

import pytest

from schemas.equipment import EquipmentCreate
from services.preventive_plan_service import validate_equipment_template
from services.equipment_crud_service import get_equipment_preventive_summary


def test_equipment_creation_accepts_optional_plan_id():
    fields = dict(name="Monitor", equipment_type_id="monitor", headquarter_id="hq",
                  service_id="uci", location_name="Sala", criticality="media",
                  operational_status="operativo", ownership="propio")
    assert EquipmentCreate(**fields).maintenance_plan_template_id is None
    assert EquipmentCreate(**fields, maintenance_plan_template_id="plan-uci").maintenance_plan_template_id == "plan-uci"


@pytest.mark.asyncio
async def test_selected_plan_must_be_active_and_match_both_service_and_type():
    db = SimpleNamespace(get=AsyncMock(return_value=SimpleNamespace(
        id="plan", is_active=True, service_id="uci", equipment_type_id="monitor",
    )))
    assert (await validate_equipment_template(db, "plan", "monitor", "uci")).id == "plan"
    for template in (
        None,
        SimpleNamespace(is_active=False, service_id="uci", equipment_type_id="monitor"),
        SimpleNamespace(is_active=True, service_id="urg", equipment_type_id="monitor"),
        SimpleNamespace(is_active=True, service_id="uci", equipment_type_id="bomba"),
    ):
        db.get.return_value = template
        with pytest.raises(ValueError, match="plan preventivo"):
            await validate_equipment_template(db, "plan", "monitor", "uci")


@pytest.mark.asyncio
async def test_equipment_summary_uses_completed_preventive_and_stored_due_date(monkeypatch):
    monkeypatch.setattr("services.preventive_protocol_catalog._SERVICES", {"uci": "90"})
    monkeypatch.setattr("services.preventive_protocol_catalog._SECTIONS", {"90": "Monitor de signos vitales"})
    db = SimpleNamespace(
        scalar=AsyncMock(side_effect=[
            SimpleNamespace(plan_template_id="p1", next_due_date=date(2027, 5, 1)),
            datetime(2026, 11, 1, 14, 0, tzinfo=timezone.utc),
        ]),
        get=AsyncMock(return_value=SimpleNamespace(id="p1", service_id="uci", name="Monitor UCI")),
    )
    equipment = SimpleNamespace(id="eq1", service_id="uci", equipment_type_name="Monitor de signos vitales",
                                service=SimpleNamespace(name="UCI"))
    assert await get_equipment_preventive_summary(db, equipment) == {
        "protocol": "PT-GBIO-90",
        "plan_name": "Monitor UCI",
        "plan_template_id": "p1",
        "last_maintenance_date": date(2026, 11, 1),
        "next_due_date": date(2027, 5, 1),
    }
