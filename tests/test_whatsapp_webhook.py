import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, ConnectError

from routes import webhook


@pytest.mark.asyncio
async def test_whatsapp_callback_verifies_plain_challenge_and_rejects_wrong_token(monkeypatch):
    monkeypatch.setattr(webhook.settings, "whatsapp_verify_token", "test-token")
    app = FastAPI()
    app.include_router(webhook.router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        params = {"hub.mode": "subscribe", "hub.verify_token": "test-token", "hub.challenge": "01234"}
        response = await client.get("/webhook", params=params)
        assert response.status_code == 200
        assert response.text == "01234"
        params["hub.verify_token"] = "wrong-token"
        assert (await client.get("/webhook", params=params)).status_code == 403


@pytest.mark.asyncio
async def test_whatsapp_callback_checks_the_signature_before_processing_events(monkeypatch):
    monkeypatch.setattr(webhook.settings, "whatsapp_app_secret", "test-secret")
    app = FastAPI()
    app.include_router(webhook.router)
    body = b'{"entry":[{"changes":[{"value":{}}]}]}'
    signature = "sha256=" + hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.post("/webhook", content=body)).status_code == 401
        headers = {"X-Hub-Signature-256": signature}
        assert (await client.post("/webhook", content=body + b" ", headers=headers)).status_code == 401
        assert (await client.post("/webhook", content=body, headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_photo_storage_failure_asks_to_resend_without_advancing_report(monkeypatch):
    monkeypatch.setattr(
        "services.session_service.get_active_session",
        AsyncMock(return_value=SimpleNamespace(current_state="WAITING_PHOTO")),
    )
    update_session = AsyncMock()
    monkeypatch.setattr("services.session_service.update_session_data", update_session)
    monkeypatch.setattr(webhook, "download_media", AsyncMock(return_value=b"photo"))
    monkeypatch.setattr(webhook, "upload_photo", AsyncMock(side_effect=ConnectError("storage unavailable")))

    reply = await webhook._handle_image(None, "test-phone", "test-media")

    assert "vuelva a enviar" in reply["text"].lower()
    update_session.assert_not_awaited()


@pytest.mark.asyncio
async def test_extra_photo_after_saved_photo_does_not_send_an_out_of_order_warning(monkeypatch):
    monkeypatch.setattr("services.session_service.get_active_session", AsyncMock(
        return_value=SimpleNamespace(current_state="WAITING_IMPACT", temporary_data={"photo_received": True}),
    ))
    assert await webhook._handle_image(None, "test-phone", "test-media") is None


@pytest.mark.asyncio
@pytest.mark.parametrize("name,next_prompt", [(None, "nombre completo"), ("Reportante", "Describa")])
async def test_qr_confirms_equipment_once_and_prompts_according_to_reporter_profile(monkeypatch, name, next_prompt):
    monkeypatch.setattr(webhook, "get_or_create_user", AsyncMock(return_value=SimpleNamespace(
        id="reporter", full_name=name, position="Biomédica",
    )))
    monkeypatch.setattr(webhook, "get_equipment_assignment_details", AsyncMock(return_value={
        "equipment_id": "monitor-id", "equipment_name": "Monitor",
        "service_name": "UCI", "location_name": "Sala de pruebas",
    }))
    monkeypatch.setattr(webhook, "create_session", AsyncMock())

    reply = await webhook._handle_qr(None, "test-phone", "MSV-002")

    assert reply["text"].count("Equipo identificado") == 1
    assert "UCI" in reply["text"] and "Sala de pruebas" in reply["text"]
    assert next_prompt in reply["text"]


@pytest.mark.asyncio
@pytest.mark.parametrize("age_seconds,should_reply", [(0, True), (1800, False)])
async def test_qr_webhook_does_not_start_reports_from_late_deliveries(monkeypatch, age_seconds, should_reply):
    monkeypatch.setattr(webhook.settings, "whatsapp_app_secret", "test-secret")
    db = SimpleNamespace(commit=AsyncMock())
    app = FastAPI()
    app.include_router(webhook.router)
    app.dependency_overrides[webhook.get_db] = lambda: db
    handle_qr = AsyncMock(return_value={"text": "Equipo identificado"})
    send_response = AsyncMock()
    monkeypatch.setattr(webhook, "_handle_qr", handle_qr)
    monkeypatch.setattr(webhook, "send_response", send_response)
    monkeypatch.setattr(webhook, "was_message_processed", AsyncMock(return_value=False))
    mark_processed = AsyncMock()
    monkeypatch.setattr(webhook, "mark_message_processed", mark_processed)
    message = {
        "id": "wamid.test-qr", "from": "test-phone", "type": "text",
        "timestamp": str(int(time.time()) - age_seconds),
        "text": {"body": 'Quiero reportar el equipo "MSV-002"'},
    }
    body = json.dumps({"entry": [{"changes": [{"value": {"messages": [message]}}]}]}).encode()
    signature = "sha256=" + hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/webhook", content=body, headers={"X-Hub-Signature-256": signature})

    assert response.status_code == 200
    assert handle_qr.await_count == send_response.await_count == int(should_reply)
    mark_processed.assert_awaited_once()
