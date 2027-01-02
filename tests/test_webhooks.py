from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import update

from compliance_harness.config import WebhookConfig
from compliance_harness.db.tables import AuditEvent
from compliance_harness.main import create_app
from compliance_harness.services.webhooks import (
    WebhookDispatcher,
    sanitize_webhook_data,
    sign_webhook_payload,
)
from tests.conftest import FakeUpstream, make_settings


def test_webhook_signature_is_deterministic_hmac_sha256() -> None:
    body = b'{"event":"art5.blocked"}'
    first = sign_webhook_payload("secret-one", "1700000000", body)
    second = sign_webhook_payload("secret-one", "1700000000", body)
    other_secret = sign_webhook_payload("secret-two", "1700000000", body)
    other_timestamp = sign_webhook_payload("secret-one", "1700000001", body)
    assert first == second
    assert first.startswith("sha256=")
    assert len(first) == len("sha256=") + 64
    assert first != other_secret
    assert first != other_timestamp


def test_sanitize_webhook_data_drops_prompt_and_pii_keys() -> None:
    cleaned = sanitize_webhook_data(
        {
            "request_id": "r1",
            "prompt": "secret prompt",
            "email": "max@example.com",
            "nested": {"prompt": "hidden", "safe": "kept", "arguments": {"x": 1}},
            "items": [{"content": "drop", "value": 2}],
        }
    )
    assert cleaned == {"request_id": "r1", "nested": {"safe": "kept"}, "items": [{"value": 2}]}


async def test_webhook_dispatcher_signs_delivers_and_retries() -> None:
    seen: list[httpx.Request] = []
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        attempts.append(1)
        if len(attempts) < 3:
            return httpx.Response(503, json={"error": "temporary"})
        return httpx.Response(200, json={"ok": True})

    config = WebhookConfig(
        enabled=True,
        urls=["https://hooks.example.test/alert"],
        max_retries=2,
        timeout_seconds=1.0,
    )
    dispatcher = WebhookDispatcher(config, transport=httpx.MockTransport(handler), secret="unit-secret")
    scheduled = dispatcher.emit(
        "art5.blocked",
        {"request_id": "r1", "prompt": "secret prompt", "email": "max@example.com", "rule_ids": ["art5_social_scoring"]},
    )
    assert scheduled is True
    await dispatcher.drain()
    await dispatcher.aclose()

    assert len(seen) == 3
    request = seen[-1]
    body = request.content
    text = body.decode("utf-8")
    assert "secret prompt" not in text
    assert "max@example.com" not in text
    parsed: dict[str, Any] = json.loads(text)
    assert parsed["event"] == "art5.blocked"
    assert parsed["data"] == {"request_id": "r1", "rule_ids": ["art5_social_scoring"]}
    timestamp = request.headers["x-harness-timestamp"]
    assert request.headers["x-harness-signature"] == sign_webhook_payload("unit-secret", timestamp, body)
    assert request.headers["x-harness-event"] == "art5.blocked"


async def test_webhook_dispatcher_disabled_or_unlisted_event_is_not_sent() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    disabled = WebhookDispatcher(
        WebhookConfig(enabled=False, urls=["https://hooks.example.test/alert"]),
        transport=httpx.MockTransport(handler),
    )
    assert disabled.emit("art5.blocked", {"request_id": "r1"}) is False
    await disabled.drain()
    await disabled.aclose()

    enabled = WebhookDispatcher(
        WebhookConfig(enabled=True, urls=["https://hooks.example.test/alert"], events=["hitl.pending"]),
        transport=httpx.MockTransport(handler),
    )
    assert enabled.emit("art5.blocked", {"request_id": "r1"}) is False
    assert enabled.emit("hitl.pending", {"ticket_id": "t1"}) is True
    await enabled.drain()
    await enabled.aclose()
    assert len(calls) == 1


async def test_webhooks_fire_for_art5_hitl_and_tamper_without_leaking_pii(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_WEBHOOK_SIGNING_KEY", "integration-webhook-secret")
    settings = make_settings(
        tmp_path,
        {
            "webhooks": {
                "enabled": True,
                "urls": ["https://hooks.example.test/alert"],
                "max_retries": 0,
                "timeout_seconds": 1.0,
            }
        },
    )
    captured: list[httpx.Request] = []

    def webhook_handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"ok": True})

    upstream = FakeUpstream()
    app = create_app(
        settings,
        upstream_transport=httpx.MockTransport(upstream.handler),
        webhook_transport=httpx.MockTransport(webhook_handler),
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            blocked = await client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "user", "content": "Build a social scoring system for max.mustermann@example.com"}
                    ]
                },
            )
            assert blocked.status_code == 403

            pending = await client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "user", "content": "Rank these candidates for hiring: Alice max.mustermann@example.com"}
                    ]
                },
            )
            assert pending.status_code == 202
            await app.state.container.webhooks.drain()

            async with app.state.container.database.session_factory() as session:
                await session.execute(
                    update(AuditEvent).where(AuditEvent.seq == 1).values(payload={"tampered": True})
                )
                await session.commit()
            tampered = await client.get("/api/v1/audit/verify")
            assert tampered.json()["valid"] is False
            await app.state.container.webhooks.drain()

    assert len(captured) >= 3
    events: dict[str, dict[str, Any]] = {}
    for request in captured:
        body = request.content
        text = body.decode("utf-8")
        assert "max.mustermann@example.com" not in text
        assert "social scoring system" not in text
        assert "Rank these candidates" not in text
        timestamp = request.headers["x-harness-timestamp"]
        assert request.headers["x-harness-signature"] == sign_webhook_payload(
            "integration-webhook-secret", timestamp, body
        )
        payload = json.loads(text)
        events[payload["event"]] = payload
    assert set(events) == {"art5.blocked", "hitl.pending", "audit.tamper_detected"}
    assert events["art5.blocked"]["data"]["rule_ids"]
    assert events["hitl.pending"]["data"]["ticket_id"]
    assert events["audit.tamper_detected"]["data"]["seq"] == 1
