from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    whatsapp_token: str
    whatsapp_phone_number_id: str
    whatsapp_verify_token: str
    whatsapp_api_version: str = "v25.0"

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    supabase_storage_bucket: str = "reportes-fotos"

    database_url: str

    google_sheets_credentials_file: str = ""
    google_sheets_spreadsheet_id: str = ""

    class Config:
        env_file = ".env"


settings = Settings()
