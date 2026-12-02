-- Fase 6: flujo de aceptación/rechazo de tickets y órdenes de servicio vinculadas.
-- Toda orden de servicio debe tener un ticket previo.

-- Campos de rechazo y aceptación en tickets
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS rejection_reason TEXT;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS rejection_notes TEXT;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS accepted_at TIMESTAMPTZ;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS rejected_at TIMESTAMPTZ;

-- Datos adicionales en órdenes de servicio
ALTER TABLE service_orders ADD COLUMN IF NOT EXISTS assigned_to TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL;
ALTER TABLE service_orders ADD COLUMN IF NOT EXISTS priority TEXT;

-- Toda orden de servicio debe venir de un ticket.
-- Si la tabla tiene órdenes huérfanas, resuélvelas antes de ejecutar esta línea.
ALTER TABLE service_orders ALTER COLUMN ticket_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tickets_rejection_reason ON tickets(rejection_reason);
CREATE INDEX IF NOT EXISTS idx_service_orders_assigned_to ON service_orders(assigned_to);
CREATE INDEX IF NOT EXISTS idx_service_orders_priority ON service_orders(priority);
