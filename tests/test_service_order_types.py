import pytest
from pydantic import ValidationError

from schemas.service_order import ServiceOrderFromTicketCreate, ServiceOrderUpdate
from schemas.ticket import TicketAccept, TicketCreate


def test_installation_can_be_created_and_selected_for_pending_order():
    assert ServiceOrderFromTicketCreate(order_type="installation").order_type == "installation"
    assert ServiceOrderUpdate(order_type="installation").order_type == "installation"


def test_installation_request_from_equipment_can_be_accepted_as_installation():
    request = TicketCreate(
        equipment_id="equipment-1",
        description="Cambiar accesorios",
        clinical_impact=3,
        report_type="installation",
    )
    assert request.report_type == TicketAccept(order_type="installation").order_type


@pytest.mark.parametrize("report_type", ["inspection", "unknown"])
def test_equipment_request_rejects_unsupported_types(report_type):
    with pytest.raises(ValidationError):
        TicketCreate(description="Revisión", clinical_impact=3, report_type=report_type)


@pytest.mark.parametrize("order_type", ["inspection", "unknown"])
def test_unsupported_order_types_are_rejected_before_database_write(order_type):
    with pytest.raises(ValidationError):
        ServiceOrderFromTicketCreate(order_type=order_type)
    with pytest.raises(ValidationError):
        ServiceOrderUpdate(order_type=order_type)
