-- Fase 5: histórico de cambios de estado operativo del equipo (paradas).
-- Permite mostrar "fuera de servicio desde ..." y mantener trazabilidad.

CREATE TABLE IF NOT EXISTS equipment_status_history (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    changed_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    service_order_id TEXT REFERENCES service_orders(id) ON DELETE SET NULL,
    notes TEXT
);

ALTER TABLE equipment_status_history ENABLE ROW LEVEL SECURITY;

CREATE INDEX IF NOT EXISTS idx_equipment_status_history_equipment_id ON equipment_status_history(equipment_id);
CREATE INDEX IF NOT EXISTS idx_equipment_status_history_changed_at ON equipment_status_history(changed_at DESC);
CREATE INDEX IF NOT EXISTS idx_equipment_status_history_service_order_id ON equipment_status_history(service_order_id);
