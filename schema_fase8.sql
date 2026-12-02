-- Fase 8: historial temporal de fases de las órdenes de servicio.
-- Aplicar manualmente después de schema_fase7.sql, antes de desplegar la API de fases.
CREATE TABLE IF NOT EXISTS service_order_phases (
    id TEXT PRIMARY KEY,
    service_order_id TEXT NOT NULL REFERENCES service_orders(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (char_length(trim(name)) BETWEEN 2 AND 100),
    notes TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    changed_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    CONSTRAINT ck_phase_interval CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE INDEX IF NOT EXISTS idx_service_order_phases_order_started
    ON service_order_phases(service_order_id, started_at);

-- Evita dos fases activas incluso ante peticiones simultáneas.
CREATE UNIQUE INDEX IF NOT EXISTS idx_service_order_phases_one_active
    ON service_order_phases(service_order_id) WHERE ended_at IS NULL;

ALTER TABLE service_order_phases ENABLE ROW LEVEL SECURITY;
-- Sin políticas de Data API; las operaciones pasan por el backend autenticado.
