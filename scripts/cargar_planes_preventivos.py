r"""Carga idempotente de plantillas revisadas; por defecto solo valida y muestra el plan.

Uso: venv\Scripts\python.exe scripts\cargar_planes_preventivos.py [--apply]
No importa PDF en tiempo de ejecución ni reemplaza plantillas editadas por usuarios.
"""
import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "planes_preventivos_revisados.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def prepare_seed(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    plans = []
    for entry in raw:
        scope = (entry["equipment_type"], entry["service"])
        if scope in seen:
            raise ValueError(f"Ámbito duplicado: {scope}")
        seen.add(scope)
        if not entry["tasks"] or not entry["source"].startswith("PT-GBIO-"):
            raise ValueError(f"Plan sin tareas u origen: {entry['name']}")
        tasks = []
        for index, row in enumerate(entry["tasks"]):
            description = row[0].strip()
            kind = row[1] if len(row) > 1 else "verification"
            unit = row[2] if len(row) > 2 else None
            source = row[3] if len(row) > 3 else entry["source"]
            if not description or kind not in ("verification", "measurement"):
                raise ValueError(f"Tarea inválida en {entry['name']}")
            if kind == "measurement" and not (unit or "").strip():
                raise ValueError(f"Falta unidad de medición: {description}")
            if kind == "verification" and unit:
                raise ValueError(f"La verificación no usa unidad: {description}")
            if not source.startswith("PT-GBIO-"):
                raise ValueError(f"Falta protocolo de origen: {description}")
            tasks.append({
                "description": description, "task_kind": kind, "unit": unit,
                "source_reference": source, "order_index": index,
            })
        plans.append({
            "name": entry["name"], "equipment_type": scope[0],
            "service": scope[1], "frequency_months": 6,
            "source": entry["source"], "tasks": tasks,
        })
    return plans


async def load_plans(plans: list[dict], apply: bool) -> None:
    from sqlalchemy import text
    from core.database import engine

    inserted = 0
    async with engine.begin() as conn:
        for plan in plans:
            type_id = (await conn.execute(
                text("SELECT id FROM equipment_types WHERE name = :name"),
                {"name": plan["equipment_type"]},
            )).scalar_one_or_none()
            if not type_id:
                raise ValueError(f"Falta tipo de equipo: {plan['equipment_type']}")
            service_id = None
            if plan["service"]:
                service_id = (await conn.execute(
                    text("SELECT id FROM services WHERE name = :name"),
                    {"name": plan["service"]},
                )).scalar_one_or_none()
                if not service_id:
                    raise ValueError(f"Falta servicio: {plan['service']}")
            existing = (await conn.execute(text("""
                SELECT id, name FROM maintenance_plan_templates
                WHERE equipment_type_id = :type_id AND service_id IS NOT DISTINCT FROM :service_id
            """), {"type_id": type_id, "service_id": service_id})).one_or_none()
            if existing:
                if existing.name != plan["name"]:
                    raise ValueError(f"Ya existe otra plantilla para {plan['equipment_type']} / {plan['service']}")
                print(f"Sin cambios: {plan['name']}")
                continue
            print(f"{'Crear' if apply else 'Preparado'}: {plan['name']} ({len(plan['tasks'])} tareas)")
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
                "description": f"Protocolo revisado: {plan['source']}. Sin criterios de aprobación automática.",
            })
            for task in plan["tasks"]:
                await conn.execute(text("""
                    INSERT INTO maintenance_plan_template_tasks
                        (id, plan_template_id, description, task_kind, unit, source_reference, order_index)
                    VALUES (:id, :plan_template_id, :description, :task_kind, :unit,
                            :source_reference, :order_index)
                """), {"id": str(uuid.uuid4()), "plan_template_id": template_id, **task})
            inserted += 1
        if apply:
            # Vincular únicamente equipos que aún no tienen plan activo. La variante
            # del servicio prevalece sobre la plantilla general del mismo tipo.
            rows = (await conn.execute(text("""
                SELECT e.id AS equipment_id, t.id AS template_id
                FROM equipment e
                JOIN LATERAL (
                    SELECT p.id FROM maintenance_plan_templates p
                    WHERE p.equipment_type_id = e.equipment_type_id
                      AND p.is_active = TRUE
                      AND (p.service_id = e.service_id OR p.service_id IS NULL)
                    ORDER BY (p.service_id IS NOT NULL) DESC
                    LIMIT 1
                ) t ON TRUE
                WHERE NOT EXISTS (
                    SELECT 1 FROM equipment_maintenance_plans emp
                    WHERE emp.equipment_id = e.id AND emp.is_active = TRUE
                )
            """))).all()
            for row in rows:
                await conn.execute(text("""
                    INSERT INTO equipment_maintenance_plans
                        (id, equipment_id, plan_template_id, start_date, next_due_date, is_active)
                    VALUES (:id, :equipment_id, :template_id, CURRENT_DATE, NULL, TRUE)
                """), {
                    "id": str(uuid.uuid4()), "equipment_id": row.equipment_id,
                    "template_id": row.template_id,
                })
            print(f"Plantillas nuevas: {inserted}; equipos vinculados: {len(rows)}.")
    await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Crear plantillas y vincular equipos en la base configurada")
    args = parser.parse_args()
    plans = prepare_seed(SOURCE)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(load_plans(plans, args.apply))


if __name__ == "__main__":
    main()
