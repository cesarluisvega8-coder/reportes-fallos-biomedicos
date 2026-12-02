-- Esquema mínimo fase 1: reportes por WhatsApp con QR e inventario básico.
-- No incluye órdenes de trabajo, intervenciones, mantenimiento ni auditoría.
-- Todas las PKs son cadenas generadas por Python (UUIDs como TEXT).

-- Sedes de la institución
CREATE TABLE IF NOT EXISTS headquarters (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Reportantes de WhatsApp (separados de auth.users de Supabase)
CREATE TABLE IF NOT EXISTS app_users (
    id TEXT PRIMARY KEY,
    phone_number TEXT NOT NULL UNIQUE,
    full_name TEXT,
    position TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Catálogo de tipos de equipo biomédico
CREATE TABLE IF NOT EXISTS equipment_types (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    prefix TEXT NOT NULL UNIQUE,
    next_sequence INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Catálogo de servicios de la institución
CREATE TABLE IF NOT EXISTS services (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    headquarter_id TEXT NOT NULL REFERENCES headquarters(id) ON DELETE RESTRICT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (name, headquarter_id)
);

-- Catálogo de ubicaciones (pertenecen a una sede; jerarquía opcional)
CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    headquarter_id TEXT NOT NULL REFERENCES headquarters(id) ON DELETE RESTRICT,
    parent_location_id TEXT REFERENCES locations(id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Equipos biomédicos
CREATE TABLE IF NOT EXISTS equipment (
    id TEXT PRIMARY KEY,
    internal_code TEXT NOT NULL UNIQUE,
    public_identifier TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,

    equipment_type_id TEXT NOT NULL REFERENCES equipment_types(id) ON DELETE RESTRICT,
    equipment_type_name TEXT NOT NULL,

    manufacturer TEXT,
    model TEXT,
    serial_number TEXT,
    inventory_number TEXT,

    headquarter_id TEXT NOT NULL REFERENCES headquarters(id) ON DELETE RESTRICT,
    service_id TEXT NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
    location_id TEXT REFERENCES locations(id) ON DELETE RESTRICT,
    location_name TEXT,

    criticality TEXT NOT NULL,
    operational_status TEXT NOT NULL,
    administrative_status TEXT,

    maintenance_frequency_months INTEGER,
    invima_registration TEXT,
    invima_risk_class TEXT,
    requires_calibration BOOLEAN DEFAULT FALSE,
    preventive_performer TEXT,
    preventive_performer_name TEXT,
    ownership TEXT NOT NULL,
    contract_reference TEXT,

    acquisition_date DATE,
    warranty_end_date DATE,

    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_equipment_headquarter ON equipment(headquarter_id);
CREATE INDEX IF NOT EXISTS idx_equipment_service ON equipment(service_id);
CREATE INDEX IF NOT EXISTS idx_equipment_location ON equipment(location_id);
CREATE INDEX IF NOT EXISTS idx_equipment_type ON equipment(equipment_type_id);

-- Asignaciones vigentes e históricas de equipos a servicio/ubicación
CREATE TABLE IF NOT EXISTS equipment_assignments (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    service_id TEXT REFERENCES services(id) ON DELETE SET NULL,
    location_id TEXT REFERENCES locations(id) ON DELETE SET NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    assigned_by TEXT REFERENCES app_users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_equipment_current_assignment
ON equipment_assignments (equipment_id)
WHERE ended_at IS NULL;

-- Sesiones de conversación de WhatsApp
CREATE TABLE IF NOT EXISTS report_sessions (
    id TEXT PRIMARY KEY,
    whatsapp_number TEXT NOT NULL,
    app_user_id TEXT REFERENCES app_users(id) ON DELETE SET NULL,
    current_state TEXT NOT NULL DEFAULT 'IDLE',
    identification_source TEXT NOT NULL DEFAULT 'none' CHECK (identification_source IN ('qr', 'none')),
    equipment_id TEXT REFERENCES equipment(id) ON DELETE SET NULL,
    temporary_data JSONB DEFAULT '{}',
    session_status TEXT NOT NULL DEFAULT 'active' CHECK (session_status IN ('active', 'cancelled', 'completed')),
    last_activity_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_report_sessions_phone ON report_sessions(whatsapp_number);
CREATE INDEX IF NOT EXISTS idx_report_sessions_status ON report_sessions(session_status);

-- Mensajes entrantes de WhatsApp (idempotencia)
CREATE TABLE IF NOT EXISTS whatsapp_inbound_messages (
    id TEXT PRIMARY KEY,
    whatsapp_message_id TEXT NOT NULL UNIQUE,
    whatsapp_number TEXT NOT NULL,
    message_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_wa_inbound_msg_id ON whatsapp_inbound_messages(whatsapp_message_id);

-- Tickets de reporte
CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    ticket_number TEXT NOT NULL UNIQUE,
    equipment_id TEXT REFERENCES equipment(id) ON DELETE SET NULL,
    reported_by TEXT REFERENCES app_users(id) ON DELETE SET NULL,
    service_id TEXT REFERENCES services(id) ON DELETE SET NULL,
    service_name_at_report TEXT,
    location_id TEXT REFERENCES locations(id) ON DELETE SET NULL,
    location_name_at_report TEXT,
    equipment_description TEXT,
    description TEXT NOT NULL,
    clinical_impact INTEGER NOT NULL CHECK (clinical_impact BETWEEN 1 AND 5),
    operational_status TEXT,
    photo_url TEXT,
    status TEXT NOT NULL DEFAULT 'ABIERTO',
    priority TEXT,
    assigned_to TEXT REFERENCES app_users(id) ON DELETE SET NULL,
    technical_diagnosis TEXT,
    observations TEXT,
    closed_at TIMESTAMPTZ,
    response_time_hours DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Adjuntos de tickets (fotografías)
CREATE TABLE IF NOT EXISTS ticket_attachments (
    id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    file_name TEXT,
    mime_type TEXT,
    uploaded_by TEXT REFERENCES app_users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Las tablas publicadas usan el backend FastAPI como único acceso de aplicación.
-- Sin políticas, anon/authenticated no acceden directamente mediante la Data API.
ALTER TABLE app_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE headquarters ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_types ENABLE ROW LEVEL SECURITY;
ALTER TABLE services ENABLE ROW LEVEL SECURITY;
ALTER TABLE locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE report_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE whatsapp_inbound_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket_attachments ENABLE ROW LEVEL SECURITY;
