import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from core.database import get_db


@pytest_asyncio.fixture
async def client(db):
    """Cliente HTTP sin autenticacion para probar endpoints publicos del frontend."""

    async def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not pytest.importorskip("os").getenv("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL no esta configurada; omitiendo tests de integracion",
    ),
]


async def test_root_serves_index_html(client):
    response = await client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "Portal Biomédico" in response.text


async def test_static_css_is_served(client):
    response = await client.get("/static/style.css")
    assert response.status_code == 200
    assert "text/css" in response.headers.get("content-type", "")
    assert "body" in response.text


async def test_static_js_is_served(client):
    response = await client.get("/static/app.js")
    assert response.status_code == 200
    assert "javascript" in response.headers.get("content-type", "")
    assert "supabase" in response.text.lower()


async def test_public_config_endpoint(client):
    response = await client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "supabase_url" in data
    assert "supabase_anon_key" in data
