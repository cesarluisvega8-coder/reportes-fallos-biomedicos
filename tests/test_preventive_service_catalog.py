import pytest

from services.preventive_protocol_catalog import documented_equipment, protocol_for_service
from schemas.maintenance_plan import MaintenancePlanTemplateCreate


def test_service_catalog_excludes_unlisted_equipment_and_supports_new_named_service(monkeypatch):
    monkeypatch.setattr("services.preventive_protocol_catalog._SERVICES", {"area de prueba": "90"})
    monkeypatch.setattr("services.preventive_protocol_catalog._SECTIONS", {"90": "Monitor|Ecógrafo"})
    assert "Ventilador" not in documented_equipment("Área de prueba")
    assert "Ecógrafo" in documented_equipment("Área de prueba")
    assert documented_equipment("Nuevo servicio sin protocolo") == []
    assert protocol_for_service("Área de prueba") == "PT-GBIO-90"


def test_new_template_requires_one_specific_service():
    with pytest.raises(ValueError):
        MaintenancePlanTemplateCreate(
            name="Monitor", equipment_type_id="monitor", tasks=[{"description": "Verificar cable"}],
        )
