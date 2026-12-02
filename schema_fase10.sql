-- Fase 10: plantillas preventivas por tipo, variantes y checklist inmutable en la OS.
-- Aplicar después de schema_fase9.sql. No importa ni modifica los PDF originales.
-- Las plantillas históricas sin tipo permanecen legibles, pero no se asignan automáticamente.

ALTER TABLE maintenance_plan_templates
    ADD COLUMN IF NOT EXISTS equipment_type_id TEXT REFERENCES equipment_types(id) ON DELETE RESTRICT,
    ADD COLUMN IF NOT EXISTS service_id TEXT REFERENCES services(id) ON DELETE RESTRICT;

ALTER TABLE maintenance_plan_template_tasks
    ADD COLUMN IF NOT EXISTS task_kind TEXT NOT NULL DEFAULT 'verification',
    ADD COLUMN IF NOT EXISTS unit TEXT,
    ADD COLUMN IF NOT EXISTS source_reference TEXT;

ALTER TABLE service_order_tasks
    ADD COLUMN IF NOT EXISTS task_kind TEXT NOT NULL DEFAULT 'verification',
    ADD COLUMN IF NOT EXISTS unit TEXT,
    ADD COLUMN IF NOT EXISTS source_reference TEXT,
    ADD COLUMN IF NOT EXISTS result TEXT,
    ADD COLUMN IF NOT EXISTS measured_value TEXT;

ALTER TABLE maintenance_plan_template_tasks
    ADD CONSTRAINT template_task_kind_valid CHECK (task_kind IN ('verification', 'measurement')),
    ADD CONSTRAINT template_task_unit_valid CHECK (task_kind = 'verification' OR nullif(trim(unit), '') IS NOT NULL);
ALTER TABLE service_order_tasks
    ADD CONSTRAINT order_task_kind_valid CHECK (task_kind IN ('verification', 'measurement')),
    ADD CONSTRAINT order_task_result_valid CHECK (result IS NULL OR result IN ('pass', 'fail', 'not_applicable')),
    ADD CONSTRAINT order_task_unit_valid CHECK (task_kind = 'verification' OR nullif(trim(unit), '') IS NOT NULL);

-- No se borran plantillas históricas; se evita duplicar ámbitos nuevos.
CREATE UNIQUE INDEX IF NOT EXISTS uq_preventive_template_scope
    ON maintenance_plan_templates (equipment_type_id, coalesce(service_id, ''))
    WHERE equipment_type_id IS NOT NULL;
-- Ya existe idx_equipment_type de la fase 3.
CREATE INDEX IF NOT EXISTS ix_preventive_template_tasks
    ON maintenance_plan_template_tasks (plan_template_id, order_index);
CREATE UNIQUE INDEX IF NOT EXISTS uq_preventive_active_assignment
    ON equipment_maintenance_plans (equipment_id) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS ix_preventive_order_tasks
    ON service_order_tasks (service_order_id, order_index);

-- Igual que en fases anteriores: acceso de clientes directos deshabilitado.
ALTER TABLE maintenance_plan_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_plan_template_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_maintenance_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE service_order_tasks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE maintenance_plan_templates, maintenance_plan_template_tasks,
    equipment_maintenance_plans, service_order_tasks FROM anon, authenticated;
