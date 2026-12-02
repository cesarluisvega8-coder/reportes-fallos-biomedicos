-- Migración fase 3: inventario de equipos con sedes, tipos y códigos internos.
-- Aplicar sobre una base que ya tenga fase 1 y fase 2 ejecutadas.
-- Todas las PKs siguen siendo cadenas UUID generadas por Python.

BEGIN;

-- ============================================================
-- Sedes
-- ============================================================
CREATE TABLE IF NOT EXISTS headquarters (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO headquarters (id, name, is_active)
VALUES ('default-headquarter', 'Sede principal', TRUE)
ON CONFLICT (name) DO NOTHING;

-- ============================================================
-- Tipos de equipo
-- ============================================================
CREATE TABLE IF NOT EXISTS equipment_types (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    prefix TEXT NOT NULL UNIQUE,
    next_sequence INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO equipment_types (id, name, prefix, next_sequence, is_active)
VALUES ('default-equipment-type', 'Sin clasificar', 'SCL', 1, TRUE)
ON CONFLICT (name) DO NOTHING;

-- ============================================================
-- Servicios: agregar sede
-- ============================================================
ALTER TABLE services
ADD COLUMN IF NOT EXISTS headquarter_id TEXT;

UPDATE services
SET headquarter_id = 'default-headquarter'
WHERE headquarter_id IS NULL;

ALTER TABLE services
ALTER COLUMN headquarter_id SET NOT NULL;

ALTER TABLE services
ADD CONSTRAINT fk_services_headquarter
FOREIGN KEY (headquarter_id) REFERENCES headquarters(id) ON DELETE RESTRICT;

ALTER TABLE services DROP CONSTRAINT IF EXISTS services_name_key;
ALTER TABLE services ADD CONSTRAINT uq_services_name_headquarter UNIQUE (name, headquarter_id);

-- ============================================================
-- Ubicaciones: agregar sede
-- ============================================================
ALTER TABLE locations
ADD COLUMN IF NOT EXISTS headquarter_id TEXT;

UPDATE locations
SET headquarter_id = 'default-headquarter'
WHERE headquarter_id IS NULL;

ALTER TABLE locations
ALTER COLUMN headquarter_id SET NOT NULL;

ALTER TABLE locations
ADD CONSTRAINT fk_locations_headquarter
FOREIGN KEY (headquarter_id) REFERENCES headquarters(id) ON DELETE RESTRICT;

-- ============================================================
-- Equipos: nuevos campos y relaciones
-- ============================================================
ALTER TABLE equipment
ADD COLUMN IF NOT EXISTS equipment_type_id TEXT,
ADD COLUMN IF NOT EXISTS equipment_type_name TEXT,
ADD COLUMN IF NOT EXISTS headquarter_id TEXT,
ADD COLUMN IF NOT EXISTS service_id TEXT,
ADD COLUMN IF NOT EXISTS location_id TEXT,
ADD COLUMN IF NOT EXISTS location_name TEXT,
ADD COLUMN IF NOT EXISTS criticality TEXT,
ADD COLUMN IF NOT EXISTS operational_status TEXT,
ADD COLUMN IF NOT EXISTS maintenance_frequency_months INTEGER,
ADD COLUMN IF NOT EXISTS invima_registration TEXT,
ADD COLUMN IF NOT EXISTS invima_risk_class TEXT,
ADD COLUMN IF NOT EXISTS requires_calibration BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS preventive_performer TEXT,
ADD COLUMN IF NOT EXISTS preventive_performer_name TEXT,
ADD COLUMN IF NOT EXISTS ownership TEXT,
ADD COLUMN IF NOT EXISTS contract_reference TEXT;

-- Normalizar tipo de equipo previo al tipo por defecto
UPDATE equipment
SET equipment_type_id = 'default-equipment-type',
    equipment_type_name = COALESCE(equipment_type, 'Sin clasificar')
WHERE equipment_type_id IS NULL;

UPDATE equipment
SET headquarter_id = 'default-headquarter'
WHERE headquarter_id IS NULL;

-- Asignar servicio/ubicación desde la asignación vigente o usar valores por defecto
UPDATE equipment e
SET service_id = COALESCE(
    (SELECT ea.service_id FROM equipment_assignments ea
     WHERE ea.equipment_id = e.id AND ea.ended_at IS NULL
     LIMIT 1),
    (SELECT id FROM services ORDER BY created_at LIMIT 1),
    'default-service'
)
WHERE e.service_id IS NULL;

UPDATE equipment e
SET location_id = COALESCE(
    (SELECT ea.location_id FROM equipment_assignments ea
     WHERE ea.equipment_id = e.id AND ea.ended_at IS NULL
     LIMIT 1),
    (SELECT id FROM locations ORDER BY created_at LIMIT 1),
    'default-location'
)
WHERE e.location_id IS NULL;

-- Valores por defecto para campos obligatorios
UPDATE equipment
SET criticality = 'media'
WHERE criticality IS NULL;

UPDATE equipment
SET operational_status = COALESCE(operational_status, 'operativo');

UPDATE equipment
SET ownership = 'propio'
WHERE ownership IS NULL;

-- Garantizar que haya al menos un servicio y una ubicación por defecto
INSERT INTO services (id, name, headquarter_id, is_active)
VALUES ('default-service', 'Sin servicio', 'default-headquarter', TRUE)
ON CONFLICT DO NOTHING;

INSERT INTO locations (id, name, headquarter_id, is_active)
VALUES ('default-location', 'Sin ubicacion', 'default-headquarter', TRUE)
ON CONFLICT DO NOTHING;

UPDATE equipment
SET service_id = 'default-service'
WHERE service_id IS NULL;

UPDATE equipment
SET location_id = 'default-location'
WHERE location_id IS NULL;

-- Hacer columnas obligatorias y agregar FKs
ALTER TABLE equipment
ALTER COLUMN equipment_type_id SET NOT NULL,
ALTER COLUMN equipment_type_name SET NOT NULL,
ALTER COLUMN headquarter_id SET NOT NULL,
ALTER COLUMN service_id SET NOT NULL,
ALTER COLUMN criticality SET NOT NULL,
ALTER COLUMN operational_status SET NOT NULL,
ALTER COLUMN ownership SET NOT NULL,
ALTER COLUMN requires_calibration SET NOT NULL;

ALTER TABLE equipment
ADD CONSTRAINT fk_equipment_type
FOREIGN KEY (equipment_type_id) REFERENCES equipment_types(id) ON DELETE RESTRICT;

ALTER TABLE equipment
ADD CONSTRAINT fk_equipment_headquarter
FOREIGN KEY (headquarter_id) REFERENCES headquarters(id) ON DELETE RESTRICT;

ALTER TABLE equipment
ADD CONSTRAINT fk_equipment_service
FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT;

ALTER TABLE equipment
ADD CONSTRAINT fk_equipment_location
FOREIGN KEY (location_id) REFERENCES locations(id) ON DELETE RESTRICT;

-- Renombrar columna antigua si aún existe
ALTER TABLE equipment DROP COLUMN IF EXISTS equipment_type;

-- Índices
CREATE INDEX IF NOT EXISTS idx_equipment_headquarter ON equipment(headquarter_id);
CREATE INDEX IF NOT EXISTS idx_equipment_service ON equipment(service_id);
CREATE INDEX IF NOT EXISTS idx_equipment_location ON equipment(location_id);
CREATE INDEX IF NOT EXISTS idx_equipment_type ON equipment(equipment_type_id);

-- RLS
ALTER TABLE headquarters ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_types ENABLE ROW LEVEL SECURITY;

COMMIT;
