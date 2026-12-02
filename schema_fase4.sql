-- Fase 4: la ubicación del equipo es texto libre.
-- La tabla locations se conserva para referencias históricas y tickets antiguos.
-- Aplicar después de fase 3 en bases existentes.

BEGIN;

ALTER TABLE equipment
    ADD COLUMN IF NOT EXISTS location_name TEXT;

-- Conserva en texto las ubicaciones ya registradas en el catálogo.
UPDATE equipment e
SET location_name = l.name
FROM locations l
WHERE e.location_id = l.id
  AND (e.location_name IS NULL OR BTRIM(e.location_name) = '');

-- location_id se mantiene nullable como compatibilidad histórica; los nuevos
-- equipos pueden guardar solo location_name sin crear una fila en locations.
ALTER TABLE equipment
    ALTER COLUMN location_id DROP NOT NULL;

COMMENT ON COLUMN equipment.location_name IS
    'Ubicación libre del equipo (servicio, sala, piso, consultorio, etc.)';

COMMIT;
