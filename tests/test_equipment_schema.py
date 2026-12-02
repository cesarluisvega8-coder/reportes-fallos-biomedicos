import uuid
import pytest
from pydantic import ValidationError

from schemas.equipment import EquipmentCreate, EquipmentUpdate
from schemas.service_order import (
    ServiceOrderResponse,
    ServiceOrderTicketSummary,
    ServiceOrderUpdate,
)


def test_equipment_location_can_be_free_text_without_a_location_catalog_id():
    equipment = EquipmentCreate(
        name="Monitor de prueba",
        equipment_type_id=str(uuid.uuid4()),
        headquarter_id=str(uuid.uuid4()),
        service_id=str(uuid.uuid4()),
        location_name="UCI, cama 4",
        criticality="alta",
        operational_status="operativo",
        ownership="propio",
    )

    assert equipment.location_name == "UCI, cama 4"
    assert equipment.location_id is None
    assert equipment.maintenance_frequency_months == 6


def test_all_new_and_updated_equipment_uses_semiannual_preventive_frequency():
    base = dict(name="Equipo", equipment_type_id="type", headquarter_id="hq",
                service_id="service", location_name="Sala", criticality="media",
                operational_status="operativo", ownership="propio")
    with pytest.raises(ValidationError):
        EquipmentCreate(**base, maintenance_frequency_months=12)
    with pytest.raises(ValidationError):
        EquipmentUpdate(maintenance_frequency_months=12)


def test_equipment_create_keeps_legacy_location_id_compatible():
    location_id = str(uuid.uuid4())
    equipment = EquipmentCreate(
        name="Monitor heredado",
        equipment_type_id=str(uuid.uuid4()),
        headquarter_id=str(uuid.uuid4()),
        service_id=str(uuid.uuid4()),
        location_id=location_id,
        criticality="media",
        operational_status="operativo",
        ownership="propio",
    )

    assert equipment.location_id == location_id


def test_pending_service_order_can_update_priority_and_assignee():
    update = ServiceOrderUpdate.model_validate(
        {"priority": "ALTA", "assigned_to": "staff-profile-1"}
    )

    assert update.model_dump(exclude_unset=True) == {
        "priority": "ALTA",
        "assigned_to": "staff-profile-1",
    }


def test_service_order_response_exposes_the_linked_ticket_summary():
    assert "ticket" in ServiceOrderResponse.model_fields


def test_service_order_ticket_summary_includes_issue_description_and_created_at():
    assert {
        "description",
        "created_at",
        "service",
        "reporter",
        "service_name_at_report",
    } <= set(ServiceOrderTicketSummary.model_fields)
