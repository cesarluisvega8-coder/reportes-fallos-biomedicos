-- Fase 9: borrador del registro institucional de servicio.
-- Aplicar manualmente después de schema_fase8.sql, antes de desplegar la API de servicio.
ALTER TABLE service_orders
    ADD COLUMN IF NOT EXISTS service_report JSONB
    CHECK (service_report IS NULL OR jsonb_typeof(service_report) = 'object');

-- El acceso permanece mediado por la API; service_orders ya tiene RLS activo.
