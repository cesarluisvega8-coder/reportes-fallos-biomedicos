import asyncio
import os
import sys

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from core.database import async_session as default_async_session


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


def _event_loop_policy():
    """Forzar SelectorEventLoop en Windows para compatibilidad con psycopg async."""
    if sys.platform == "win32":
        # WindowsSelectorEventLoopPolicy esta deprecado en Python 3.14,
        # pero sigue siendo necesario para psycopg hasta que haya alternativa.
        policy = asyncio.WindowsSelectorEventLoopPolicy()
        asyncio.set_event_loop_policy(policy)


@pytest.fixture
def event_loop():
    _event_loop_policy()
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_db_available() -> bool:
    """Indica si hay una base de datos de prueba configurada."""
    return bool(os.getenv("TEST_DATABASE_URL"))


@pytest.fixture
async def db(test_db_available):
    """Sesion async para tests de integracion.

    Si TEST_DATABASE_URL esta configurada, se usa ese engine aislado.
    Si no, se usan los numeros de prueba y se limita la limpieza a esos registros.
    """
    _event_loop_policy()

    test_url = os.getenv("TEST_DATABASE_URL")
    if test_url:
        engine = create_async_engine(test_url, connect_args={"prepare_threshold": None})
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
    else:
        session_factory = default_async_session

    async with session_factory() as session:
        yield session
