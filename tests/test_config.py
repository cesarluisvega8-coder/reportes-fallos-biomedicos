from core.config import Settings


def test_settings_ignore_test_only_environment_variable(monkeypatch):
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://test-only")

    settings = Settings(
        _env_file=None,
        whatsapp_token="test-token",
        whatsapp_phone_number_id="test-phone-id",
        whatsapp_verify_token="test-verify-token",
        supabase_url="https://example.supabase.co",
        supabase_anon_key="test-anon-key",
        supabase_service_role_key="test-service-role-key",
        database_url="postgresql+psycopg://app-db",
    )

    assert settings.database_url == "postgresql+psycopg://app-db"
