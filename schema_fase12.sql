-- Vínculos explícitos entre servicios y tipos del catálogo para planes preventivos.
CREATE TABLE IF NOT EXISTS public.preventive_service_equipment_types (
    service_id TEXT NOT NULL REFERENCES public.services(id) ON DELETE RESTRICT,
    equipment_type_id TEXT NOT NULL REFERENCES public.equipment_types(id) ON DELETE RESTRICT,
    PRIMARY KEY (service_id, equipment_type_id)
);

CREATE INDEX IF NOT EXISTS ix_preventive_service_equipment_types_type
    ON public.preventive_service_equipment_types (equipment_type_id);

INSERT INTO public.preventive_service_equipment_types (service_id, equipment_type_id)
SELECT DISTINCT service_id, equipment_type_id
FROM public.maintenance_plan_templates
WHERE service_id IS NOT NULL AND equipment_type_id IS NOT NULL
ON CONFLICT DO NOTHING;

ALTER TABLE public.preventive_service_equipment_types ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.preventive_service_equipment_types FROM PUBLIC, anon, authenticated;
