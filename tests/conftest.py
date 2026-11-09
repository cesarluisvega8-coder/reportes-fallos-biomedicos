import asyncio
import sys
import pytest


@pytest.fixture
def event_loop():
    """Forzar SelectorEventLoop en Windows para compatibilidad con psycopg async."""
    if sys.platform == "win32":
        # WindowsSelectorEventLoopPolicy está deprecado en Python 3.14,
        # pero sigue siendo necesario para psycopg hasta que haya alternativa.
        policy = asyncio.WindowsSelectorEventLoopPolicy()
        asyncio.set_event_loop_policy(policy)
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
