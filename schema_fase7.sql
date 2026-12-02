-- ============================================================
-- Fase 7: trazabilidad y clasificación de tickets creados desde el portal
-- ============================================================

ALTER TABLE tickets
ADD COLUMN IF NOT EXISTS created_by_staff_profile_id TEXT REFERENCES staff_profiles(id);

ALTER TABLE tickets
ADD COLUMN IF NOT EXISTS report_type TEXT DEFAULT 'corrective';

CREATE INDEX IF NOT EXISTS idx_tickets_created_by_staff_profile_id
ON tickets(created_by_staff_profile_id);
