import asyncio
import os
import sys
from urllib.parse import urlsplit

import pytest
import pytest_asyncio
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

load_dotenv()

from core.config import settings


# Numeros de telefono que usan los tests de integracion.
# El helper de limpieza solo borra registros asociados a estos numeros,
# nunca tablas completas, para proteger datos reales.
TEST_PHONE_PREFIXES = (
    "573009990001",
    "573009990002",
    "573009990003",
    "573009990004",
    "573009990005",
    "573009990006",
)


def _supabase_project_ref(url: str) -> str | None:
    """Obtiene el ref desde usuario pooler o host directo, sin exponer credenciales."""
    parsed = urlsplit(url)
    username = parsed.username or ""
    if username.startswith("postgres."):
        return username.partition(".")[2].lower()

    hostname = (parsed.hostname or "").lower()
    if hostname.startswith("db.") and hostname.endswith(".supabase.co"):
        return hostname.removeprefix("db.").removesuffix(".supabase.co")
    return None


@pytest.fixture(scope="session")
def event_loop_policy():
    """Forzar SelectorEventLoop en Windows para compatibilidad con psycopg async."""
    if sys.platform == "win32":
        # WindowsSelectorEventLoopPolicy esta deprecado en Python 3.14,
        # pero sigue siendo necesario para psycopg hasta que haya alternativa.
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.get_event_loop_policy()


@pytest_asyncio.fixture
async def db():
    """Sesion async para tests de integracion.

    Siempre exige TEST_DATABASE_URL; nunca usa la conexión de aplicación para
    proteger la base productiva aunque un test se ejecute por error sin URL.
    """
    test_url = os.getenv("TEST_DATABASE_URL")
    if not test_url:
        pytest.skip("TEST_DATABASE_URL no está configurada; no se conectará a la base de aplicación")

    test_project_ref = _supabase_project_ref(test_url)
    app_project_ref = _supabase_project_ref(settings.database_url)
    if not test_project_ref:
        pytest.fail("No se pudo verificar el proyecto Supabase de TEST_DATABASE_URL; tests bloqueados por seguridad.")
    if app_project_ref and test_project_ref == app_project_ref:
        pytest.fail("TEST_DATABASE_URL apunta al mismo proyecto Supabase que la aplicación; tests bloqueados.")

    engine = create_async_engine(
        test_url,
        connect_args={"prepare_threshold": None},
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            yield session
    finally:
        await engine.dispose()
