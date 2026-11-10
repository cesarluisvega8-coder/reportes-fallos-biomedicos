-- Esquema fase 2: activo biomédico con documentos, mantenimiento y calibraciones.
-- Acumula tablas a fase 1 sin alterar las existentes: app_users, services, locations,
-- equipment, equipment_assignments, report_sessions, whatsapp_inbound_messages,
-- tickets, ticket_attachments.
-- Todas las PKs de usuario son cadenas UUID generadas por Python; staff_profiles referencia auth.users con UUID.

-- ============================================================
-- Catálogo de tipos de documento (ampliable por Biomédica)
-- ============================================================
CREATE TABLE IF NOT EXISTS equipment_document_types (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,            -- Ej: "Hoja de vida", "Manual", "Certificado de calibración"
    description TEXT,
    requires_validity BOOLEAN DEFAULT FALSE,
    requires_attachment BOOLEAN DEFAULT TRUE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Aplicación de documentos por equipo
-- ============================================================
CREATE TABLE IF NOT EXISTS equipment_document_requirements (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    document_type_id TEXT NOT NULL REFERENCES equipment_document_types(id) ON DELETE CASCADE,
    applicability TEXT NOT NULL DEFAULT 'required' CHECK (applicability IN ('required','optional','not_applicable')),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (equipment_id, document_type_id)
);

-- ============================================================
-- Esquemas preventivos reutilizables
-- ============================================================
CREATE TABLE IF NOT EXISTS maintenance_plan_templates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    default_frequency_months INTEGER CHECK (default_frequency_months IS NULL OR default_frequency_months > 0),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS maintenance_plan_template_tasks (
    id TEXT PRIMARY KEY,
    plan_template_id TEXT NOT NULL REFERENCES maintenance_plan_templates(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    estimated_duration_minutes INTEGER CHECK (estimated_duration_minutes IS NULL OR estimated_duration_minutes >= 0),
    order_index INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Asignación de esquemas a equipos
-- ============================================================
CREATE TABLE IF NOT EXISTS equipment_maintenance_plans (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    plan_template_id TEXT NOT NULL REFERENCES maintenance_plan_templates(id) ON DELETE RESTRICT,
    start_date DATE NOT NULL,
    next_due_date DATE,
    custom_frequency_months INTEGER CHECK (custom_frequency_months IS NULL OR custom_frequency_months > 0),
    notes TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Personal interno del portal (separado de app_users)
-- ============================================================
CREATE TABLE IF NOT EXISTS staff_profiles (
    id TEXT PRIMARY KEY,
    auth_user_id UUID UNIQUE NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    position TEXT,
    role TEXT NOT NULL DEFAULT 'technician' CHECK (role IN ('admin','biomedical_engineer','technician','viewer')),
    phone_number TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Órdenes de servicio
-- ============================================================
CREATE TABLE IF NOT EXISTS service_orders (
    id TEXT PRIMARY KEY,
    order_number TEXT NOT NULL UNIQUE,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    order_type TEXT NOT NULL CHECK (order_type IN ('preventive','corrective','calibration','installation','other')),
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','ticket','plan')),
    ticket_id TEXT REFERENCES tickets(id) ON DELETE SET NULL,
    equipment_maintenance_plan_id TEXT REFERENCES equipment_maintenance_plans(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','in_progress','waiting_parts','completed','cancelled')),
    scheduled_date DATE,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    performed_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    assisted_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    result_notes TEXT,
    downtime_hours DOUBLE PRECISION CHECK (downtime_hours IS NULL OR downtime_hours >= 0),
    created_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS service_order_tasks (
    id TEXT PRIMARY KEY,
    service_order_id TEXT NOT NULL REFERENCES service_orders(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    is_completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    completed_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    notes TEXT,
    order_index INTEGER DEFAULT 0
);

-- ============================================================
-- Documentos adjuntos a un equipo
-- ============================================================
CREATE TABLE IF NOT EXISTS equipment_documents (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    document_type_id TEXT NOT NULL REFERENCES equipment_document_types(id) ON DELETE RESTRICT,
    title TEXT,
    storage_path TEXT NOT NULL,            -- Ruta privada en Supabase Storage
    file_name TEXT,
    mime_type TEXT,
    issue_date DATE,
    expiry_date DATE,
    version TEXT,
    notes TEXT,
    service_order_id TEXT REFERENCES service_orders(id) ON DELETE SET NULL,
    uploaded_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Calibraciones
-- ============================================================
CREATE TABLE IF NOT EXISTS calibrations (
    id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    service_order_id TEXT UNIQUE REFERENCES service_orders(id) ON DELETE RESTRICT,
    equipment_document_id TEXT UNIQUE REFERENCES equipment_documents(id) ON DELETE RESTRICT,
    calibration_date DATE NOT NULL,
    next_calibration_date DATE CHECK (next_calibration_date IS NULL OR next_calibration_date >= calibration_date),
    performed_by TEXT,                     -- Nombre del técnico o empresa externa
    is_external BOOLEAN DEFAULT FALSE,
    result TEXT NOT NULL DEFAULT 'pending' CHECK (result IN ('approved','conditional','rejected','pending')),
    result_notes TEXT,
    measurements JSONB CHECK (measurements IS NULL OR jsonb_typeof(measurements) = 'object'),
    created_by TEXT REFERENCES staff_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Índices recomendados
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_equipment_documents_equipment ON equipment_documents(equipment_id);
CREATE INDEX IF NOT EXISTS idx_equipment_documents_type ON equipment_documents(document_type_id);
CREATE INDEX IF NOT EXISTS idx_service_orders_equipment ON service_orders(equipment_id);
CREATE INDEX IF NOT EXISTS idx_service_orders_ticket ON service_orders(ticket_id);
CREATE INDEX IF NOT EXISTS idx_service_orders_status ON service_orders(status);
CREATE INDEX IF NOT EXISTS idx_calibrations_equipment ON calibrations(equipment_id);
CREATE INDEX IF NOT EXISTS idx_calibrations_next_date ON calibrations(next_calibration_date);

-- Las tablas publicadas usan el backend FastAPI como único acceso de aplicación.
-- Sin políticas, anon/authenticated no acceden directamente mediante la Data API.
ALTER TABLE equipment_document_types ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_document_requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_plan_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_plan_template_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE equipment_maintenance_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE staff_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE service_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE service_order_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE calibrations ENABLE ROW LEVEL SECURITY;
