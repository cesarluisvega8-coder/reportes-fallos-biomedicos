from services.storage_service import whatsapp_photo_object_key


def test_whatsapp_photo_can_only_be_read_from_its_configured_private_bucket(monkeypatch):
    monkeypatch.setattr("services.storage_service.settings.supabase_url", "https://example.supabase.co")
    monkeypatch.setattr("services.storage_service.settings.supabase_storage_bucket", "reportes-fotos")
    prefix = "https://example.supabase.co/storage/v1/object"
    assert whatsapp_photo_object_key(f"{prefix}/authenticated/reportes-fotos/photo.jpg") == "photo.jpg"
    assert whatsapp_photo_object_key(f"{prefix}/public/reportes-fotos/photo.jpg") == "photo.jpg"
    assert whatsapp_photo_object_key(f"{prefix}/authenticated/documentos-equipos/photo.jpg") is None
    assert whatsapp_photo_object_key("https://other.example/photo.jpg") is None
    assert whatsapp_photo_object_key(f"{prefix}/authenticated/reportes-fotos/../photo.jpg") is None
