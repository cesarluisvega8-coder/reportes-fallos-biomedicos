from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    whatsapp_token: str = Field(repr=False)
    whatsapp_phone_number_id: str
    whatsapp_report_number: str = ""
    whatsapp_verify_token: str = Field(repr=False)
    whatsapp_app_secret: str = Field(default="", repr=False)
    whatsapp_api_version: str = "v25.0"

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str = Field(repr=False)
    supabase_storage_bucket: str = "reportes-fotos"
    supabase_document_bucket: str = "documentos-equipos"

    database_url: str = Field(repr=False)

settings = Settings()
