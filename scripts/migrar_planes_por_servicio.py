"""Expande las seis plantillas revisadas a variantes por servicio documentado.

Por defecto solo previsualiza. --apply crea variantes sin sobrescribir ediciones,
desactiva las generales y reconcilia asignaciones; nunca borra órdenes ni tareas.
"""
import argparse
import asyncio
import sys
import uuid
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.cargar_planes_preventivos import prepare_seed
from services.preventive_protocol_catalog import documented_type, protocol_for_service


def target_variants(plans: list[dict], services: list[dict]) -> dict[tuple[str, str], dict]:
    variants = {}
    for service in services:
        protocol = protocol_for_service(service["name"])
        if not protocol:
            continue
        for plan in plans:
            if documented_type(plan["equipment_type"], service["name"]):
                candidate = plan if plan["service"] == service["name"] else {
                    **plan, "service": service["name"],
                    "name": f'{plan["equipment_type"]} · {service["name"]} · Preventivo semestral',
                }
                key = (service["id"], plan["equipment_type"])
                if key not in variants or plan["service"] == service["name"]:
                    variants[key] = candidate
    return variants


async def migrate(apply: bool) -> None:
    from core.database import engine

    plans = prepare_seed(ROOT / "data/planes_preventivos_revisados.json")
    async with engine.begin() as conn:
        services = (await conn.execute(text("SELECT id, name FROM services"))).mappings().all()
        types = (await conn.execute(text("SELECT id, name FROM equipment_types"))).mappings().all()
        type_ids = {row["name"]: row["id"] for row in types}
        variants = target_variants(plans, services)
        for (service_id, type_name), plan in variants.items():
            type_id = type_ids.get(type_name)
            if not type_id:
                continue
            existing = (await conn.execute(text("""
                SELECT id FROM maintenance_plan_templates
                WHERE service_id = :service_id AND equipment_type_id = :type_id
            """), {"service_id": service_id, "type_id": type_id})).scalar_one_or_none()
            if existing:
                print(f"Conservar variante existente: {plan['name']}")
                continue
            print(f"Crear: {plan['name']} ({len(plan['tasks'])} tareas)")
            if not apply:
                continue
            template_id = str(uuid.uuid4())
            await conn.execute(text("""
                INSERT INTO maintenance_plan_templates
                    (id, name, description, equipment_type_id, service_id, default_frequency_months, is_active)
                VALUES (:id, :name, :description, :type_id, :service_id, 6, TRUE)
            """), {
                "id": template_id, "name": plan["name"], "type_id": type_id,
                "service_id": service_id,
                "description": f"Protocolo del servicio: {protocol_for_service(next(s['name'] for s in services if s['id'] == service_id))}. "
                               f"Actividades revisadas originalmente en {plan['source']}; verificar aplicabilidad por modelo.",
            })
            for task in plan["tasks"]:
                await conn.execute(text("""
                    INSERT INTO maintenance_plan_template_tasks
                        (id, plan_template_id, description, task_kind, unit, source_reference, order_index)
                    VALUES (:id, :template_id, :description, :task_kind, :unit, :source_reference, :order_index)
                """), {"id": str(uuid.uuid4()), "template_id": template_id, **task})
        if apply:
            # Retener plantillas y tareas históricas: pueden tener órdenes asociadas.
            await conn.execute(text("""
                UPDATE maintenance_plan_templates SET is_active = FALSE
                WHERE service_id IS NULL AND equipment_type_id IS NOT NULL
            """))
            # Reasignar sin perder programación: la orden conserva sus propias tareas copiadas.
            await conn.execute(text("""
                UPDATE equipment_maintenance_plans emp SET is_active = FALSE
                FROM equipment e, maintenance_plan_templates old
                WHERE emp.equipment_id = e.id AND emp.plan_template_id = old.id
                  AND emp.is_active AND old.equipment_type_id IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM maintenance_plan_templates exact
                      WHERE exact.equipment_type_id = e.equipment_type_id
                        AND exact.service_id = e.service_id AND exact.is_active
                  )
            """))
            await conn.execute(text("""
                WITH replacement AS (
                    SELECT emp.id, exact.id AS target_id
                    FROM equipment_maintenance_plans emp
                    JOIN equipment e ON e.id = emp.equipment_id
                    JOIN maintenance_plan_templates old ON old.id = emp.plan_template_id
                    JOIN maintenance_plan_templates exact ON exact.equipment_type_id = e.equipment_type_id
                      AND exact.service_id = e.service_id AND exact.is_active
                    WHERE emp.is_active AND old.equipment_type_id IS NOT NULL
                      AND emp.plan_template_id <> exact.id
                )
                UPDATE equipment_maintenance_plans emp SET plan_template_id = replacement.target_id
                FROM replacement WHERE emp.id = replacement.id
            """))
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(migrate(args.apply))
