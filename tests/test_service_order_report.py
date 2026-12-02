from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from schemas import service_order
from services import equipment_file_service


def test_service_report_preserves_exact_material_values():
    report = service_order.ServiceReport(
        faults=["accessories", "other"],
        fault_other="Cable desgastado",
        procedure="Se instaló el cable nuevo",
        measures=["replacement", "function_test"],
        materials=[{"code": "A-1", "description": "Cable", "quantity": "2", "value": "0.10"}],
        final_status="working",
    )
    assert report.materials[0].value == Decimal("0.10")
    assert report.model_dump(mode="json")["materials"][0]["value"] == "0.10"


@pytest.mark.parametrize("payload", [
    {"faults": ["none", "mechanical"]},
    {"faults": ["other"]},
    {"measures": ["other"]},
    {"materials": [{"description": "Cable", "quantity": 0, "value": "1.00"}]},
])
def test_invalid_service_details_are_rejected(payload):
    with pytest.raises(ValidationError):
        service_order.ServiceReport(**payload)


@pytest.mark.parametrize("order_type,status", [
    ("preventive", "in_progress"),
    ("corrective", "pending"),
    ("installation", "completed"),
])
def test_only_open_service_orders_accept_service_report(order_type, status):
    with pytest.raises(ValueError):
        equipment_file_service.validate_service_report_edit(
            SimpleNamespace(order_type=order_type, status=status)
        )


def test_corrective_order_requires_procedure_and_final_status_to_close():
    with pytest.raises(ValueError):
        equipment_file_service.validate_service_report_close(
            SimpleNamespace(order_type="corrective", service_report={"procedure": "Cambio de cable"})
        )


def test_installation_report_with_procedure_and_final_status_can_close():
    equipment_file_service.validate_service_report_close(
        SimpleNamespace(order_type="installation", service_report={
            "procedure": "Se instalaron accesorios", "final_status": "working"
        })
    )
