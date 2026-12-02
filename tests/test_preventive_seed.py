import json

import pytest

from scripts.cargar_planes_preventivos import prepare_seed
from scripts.migrar_planes_por_servicio import target_variants


@pytest.fixture
def sample_plans(tmp_path):
    path = tmp_path / "planes.json"
    path.write_text(json.dumps([
        {"name": "Plan monitor", "equipment_type": "Monitor", "service": None,
         "source": "PT-GBIO-90 p.1", "tasks": [["Revisar cable"]]},
        {"name": "Plan monitor de prueba", "equipment_type": "Monitor", "service": "Área de prueba",
         "source": "PT-GBIO-90 p.2", "tasks": [["Registrar valor de ejemplo", "measurement", "%"]]},
    ]), encoding="utf-8")
    return prepare_seed(path)


def test_seed_loads_semiannual_plans_with_a_source(sample_plans):
    plans = sample_plans
    assert {p["equipment_type"] for p in plans} == {"Monitor"}
    assert len(plans) == 2
    assert all(p["frequency_months"] == 6 and p["tasks"] for p in plans)
    assert all(t["source_reference"].startswith("PT-GBIO-") for p in plans for t in p["tasks"])


def test_seed_retains_measurement_units_in_a_service_variant(sample_plans):
    general = next(p for p in sample_plans if p["service"] is None)
    variant = next(p for p in sample_plans if p["service"] == "Área de prueba")
    assert [t["unit"] for t in variant["tasks"] if t["task_kind"] == "measurement"] == ["%"]
    assert not any(t["task_kind"] == "measurement" for t in general["tasks"])


def test_seed_rejects_measurement_without_unit(tmp_path):
    bad = tmp_path / "plans.json"
    bad.write_text('[{"name":"X","equipment_type":"Monitor","service":null,"source":"PT-GBIO-09 p.3",'
                   '"tasks":[["Medir","measurement"]]}]', encoding="utf-8")
    with pytest.raises(ValueError, match="unidad"):
        prepare_seed(bad)


def test_target_variants_only_uses_documented_service_type_pairs(monkeypatch, sample_plans):
    monkeypatch.setattr("services.preventive_protocol_catalog._SERVICES", {"area de prueba": "90"})
    monkeypatch.setattr("services.preventive_protocol_catalog._SECTIONS", {"90": "Monitor"})
    variants = target_variants(sample_plans, [
        {"id": "test", "name": "Área de prueba"}, {"id": "other", "name": "Otra área"},
    ])
    assert set(variants) == {("test", "Monitor")}
    assert variants[("test", "Monitor")]["source"] == "PT-GBIO-90 p.2"
