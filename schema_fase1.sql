-- Esquema mínimo fase 1: reportes por WhatsApp con QR e inventario básico.
-- No incluye órdenes de trabajo, intervenciones, mantenimiento ni auditoría.

-- Eliminar tablas antiguas de prueba (sin datos productivos)
DROP TABLE IF EXISTS conversation_states CASCADE;
DROP TABLE IF EXISTS tickets CASCADE;
DROP TABLE IF EXISTS users CASCADE;

-- Reportantes de WhatsApp (separados de auth.users de Supabase)
CREATE TABLE IF NOT EXISTS app_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_number TEXT NOT NULL UNIQUE,
    full_name TEXT,
    position TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Catálogo de servicios de la institución
CREATE TABLE IF NOT EXISTS services (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Catálogo de ubicaciones (jerarquía opcional por parent_location_id)
CREATE TABLE IF NOT EXISTS locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    parent_location_id UUID REFERENCES locations(id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Equipos biomédicos
CREATE TABLE IF NOT EXISTS equipment (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    internal_code TEXT NOT NULL UNIQUE,
    public_identifier TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    equipment_type TEXT,
    manufacturer TEXT,
    model TEXT,
    serial_number TEXT,
    inventory_number TEXT,
    risk_class TEXT,
    operational_status TEXT,
    administrative_status TEXT,
    acquisition_date DATE,
    warranty_end_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Asignaciones vigentes e históricas de equipos a servicio/ubicación
CREATE TABLE IF NOT EXISTS equipment_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    service_id UUID REFERENCES services(id) ON DELETE SET NULL,
    location_id UUID REFERENCES locations(id) ON DELETE SET NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    assigned_by UUID REFERENCES app_users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_equipment_current_assignment
ON equipment_assignments (equipment_id)
WHERE ended_at IS NULL;

-- Sesiones de conversación de WhatsApp
CREATE TABLE IF NOT EXISTS report_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    whatsapp_number TEXT NOT NULL,
    app_user_id UUID REFERENCES app_users(id) ON DELETE SET NULL,
    current_state TEXT NOT NULL DEFAULT 'IDLE',
    identification_source TEXT NOT NULL DEFAULT 'none' CHECK (identification_source IN ('qr', 'none')),
    equipment_id UUID REFERENCES equipment(id) ON DELETE SET NULL,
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
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    whatsapp_message_id TEXT NOT NULL UNIQUE,
    whatsapp_number TEXT NOT NULL,
    message_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_wa_inbound_msg_id ON whatsapp_inbound_messages(whatsapp_message_id);

-- Tickets de reporte
CREATE TABLE IF NOT EXISTS tickets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_number TEXT NOT NULL UNIQUE,
    equipment_id UUID REFERENCES equipment(id) ON DELETE SET NULL,
    reported_by UUID REFERENCES app_users(id) ON DELETE SET NULL,
    service_id UUID REFERENCES services(id) ON DELETE SET NULL,
    service_name_at_report TEXT,
    location_id UUID REFERENCES locations(id) ON DELETE SET NULL,
    location_name_at_report TEXT,
    equipment_description TEXT,
    description TEXT NOT NULL,
    clinical_impact INTEGER NOT NULL CHECK (clinical_impact BETWEEN 1 AND 5),
    operational_status TEXT,
    photo_url TEXT,
    status TEXT NOT NULL DEFAULT 'ABIERTO',
    priority TEXT,
    assigned_to UUID REFERENCES app_users(id) ON DELETE SET NULL,
    technical_diagnosis TEXT,
    observations TEXT,
    closed_at TIMESTAMPTZ,
    response_time_hours DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Adjuntos de tickets (fotografías)
CREATE TABLE IF NOT EXISTS ticket_attachments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id UUID NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    file_name TEXT,
    mime_type TEXT,
    uploaded_by UUID REFERENCES app_users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
