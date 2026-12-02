-- Identificador del protocolo copiado al crear la OS; no cambia con la plantilla.
ALTER TABLE service_orders ADD COLUMN IF NOT EXISTS preventive_protocol TEXT;
