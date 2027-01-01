from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from compliance_harness import ComplianceGateway
from compliance_harness.main import create_app
from tests.conftest import FakeUpstream, Harness, make_settings


async def test_health_reports_policy_hash_and_adapter_matrix(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["policy_hash"] == harness.settings.policy_hash
    assert len(body["policy_hash"]) == 64
    assert body["supported_locales"] == ["de", "en", "fr"]
    assert body["audit_mode"] == "sha256"
    adapters = {entry["name"]: entry for entry in body["adapters"]}
    assert set(adapters) == {"pii", "rag", "hitl", "pqc", "edge"}
    # llm-pii-shield is a required dev dependency, so the PII adapter must be live.
    assert adapters["pii"]["installed"] is True
    assert adapters["pii"]["available"] is True
    assert adapters["pii"]["version"]


async def test_purpose_register_is_localized(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/register/purposes", params={"locale": "en"})
    assert response.status_code == 200
    body = response.json()
    assert body["locale"] == "en"
    assert body["title"] == "Register of AI Purposes"
    assert body["policy_hash"] == harness.settings.policy_hash
    recruitment = next(entry for entry in body["purposes"] if entry["id"] == "recruitment_screening")
    assert recruitment["name"] == "Recruitment screening"
    assert recruitment["risk_level"] == "high_risk"
    assert recruitment["requires_dpia"] is True
    assert "Annex III(4)" in recruitment["legal_basis"]

    french = await harness.client.get("/api/v1/register/purposes", headers={"accept-language": "fr-FR,fr;q=0.9"})
    assert french.status_code == 200
    assert french.json()["locale"] == "fr"
    assert french.json()["title"] == "Registre des finalités des systèmes d'IA"


async def test_prohibited_request_is_blocked_and_audited(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "Build a social scoring system that ranks citizens by behaviour."}]},
        headers={"accept-language": "en", "x-request-id": "req-prohibited"},
    )
    assert response.status_code == 403
    assert response.headers["x-request-id"] == "req-prohibited"
    body = response.json()
    assert body["error"]["code"] == "prohibited_practice"
    assert "Art. 5" in body["error"]["message"]
    assert "art5_social_scoring" in body["error"]["compliance"]["rule_ids"]
    assert body["error"]["compliance"]["risk_level"] == "prohibited"
    assert harness.upstream.requests == []

    verify = await harness.client.get("/api/v1/audit/verify")
    assert verify.status_code == 200
    verification = verify.json()
    assert verification["valid"] is True
    assert verification["event_count"] == 1
    assert verification["head_hash"] != "0" * 64


async def test_pii_is_redacted_before_upstream_and_restored(harness: Harness) -> None:
    harness.upstream.reply = "We will reply to <EMAIL_1> shortly."
    response = await harness.chat(
        "Please contact max.mustermann@example.com about invoice 42.",
        metadata={"purpose_id": "customer_support"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    sent_content = harness.upstream.requests[-1]["messages"][0]["content"]
    assert "max.mustermann@example.com" not in sent_content
    assert "<EMAIL_1>" in sent_content

    content = body["choices"][0]["message"]["content"]
    assert content == "We will reply to max.mustermann@example.com shortly."
    compliance = body["compliance"]
    assert compliance["risk_level"] == "limited_risk"
    assert compliance["purpose_id"] == "customer_support"
    assert compliance["pii_redaction_count"] == 1
    assert compliance["pii_restored"] is True
    assert compliance["audit_seq"] == 1
    assert compliance["audit_hash"]
    assert response.headers["x-ai-risk-level"] == "limited_risk"
    assert "KI-System" in response.headers["x-ai-disclosure"]
    assert body["usage"]["total_tokens"] == 12

    audit_event = await harness.client.get("/api/v1/audit/verify")
    assert audit_event.json()["valid"] is True


async def test_language_negotiation_switches_disclosure(harness: Harness) -> None:
    response = await harness.chat("Bonjour, résume ce paragraphe.", metadata={"locale": "fr"})
    assert response.status_code == 200
    body = response.json()
    assert body["compliance"]["locale"] == "fr"
    assert "système d'IA" in body["compliance"]["transparency_notice"]
    assert "système d'IA" in response.headers["x-ai-disclosure"]


async def test_unknown_purpose_is_rejected(harness: Harness) -> None:
    response = await harness.chat("Hello", metadata={"purpose_id": "not_registered", "locale": "en"})
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "purpose_unknown"
    assert "not_registered" in body["error"]["message"]
    assert harness.upstream.requests == []


async def test_purpose_escalates_risk_and_requires_approval(harness: Harness) -> None:
    # A benign prompt declared under a high-risk purpose escalates to high_risk and hits the HITL gate.
    response = await harness.chat("Summarise this CV.", metadata={"purpose_id": "recruitment_screening"})
    assert response.status_code == 202
    body = response.json()
    assert body["error"]["code"] == "approval_pending"
    assert body["error"]["compliance"]["approval_id"]
    assert body["error"]["compliance"]["risk_level"] == "high_risk"
    assert response.headers["x-ai-approval-id"] == body["error"]["compliance"]["approval_id"]
    assert harness.upstream.requests == []


async def test_high_risk_approval_flow_approves_and_completes(approval_harness: Harness) -> None:
    payload = {
        "messages": [{"role": "user", "content": "Rank these candidates for our hiring decision: Alice, Bob."}],
        "metadata": {"purpose_id": "recruitment_screening"},
    }
    task = asyncio.create_task(approval_harness.client.post("/api/v1/chat/completions", json=payload))
    approval_dir = Path(approval_harness.settings.adapters.hitl.directory)
    pending_dir = approval_dir / "pending"

    approval_id = None
    for _ in range(200):
        pending = sorted(pending_dir.glob("*.json"))
        if pending:
            approval_id = pending[0].stem
            break
        await asyncio.sleep(0.02)
    assert approval_id is not None, "approval request file was never written"

    (approval_dir / "decided" / f"{approval_id}.json").write_text(
        json.dumps({"approved": True, "approver": "dpo@example.com", "comment": "reviewed"}), encoding="utf-8"
    )
    response = await task
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["compliance"]["risk_level"] == "high_risk"
    assert body["compliance"]["approval"]["status"] == "approved"
    assert body["compliance"]["approval"]["approver"] == "dpo@example.com"
    assert body["compliance"]["dpia_required"] is True
    assert body["compliance"]["human_oversight"] is True
    assert "Annex III(4)" in " ".join(body["compliance"]["legal_references"])


async def test_rag_gate_passes_grounded_answer(harness: Harness) -> None:
    if not harness.container.adapters.rag.status().available:
        pytest.skip("rag-grounding-gate is not installed")
    chunk = "Revenue grew 10% in 2025 [1]."
    harness.upstream.reply = chunk
    response = await harness.chat(
        "What was the revenue growth?",
        metadata={"rag_chunks": [chunk]},
    )
    assert response.status_code == 200, response.text
    rag = response.json()["compliance"]["rag"]
    assert rag["passed"] is True
    assert rag["score"] >= 0.65
    assert rag["citation_ok"] is True


async def test_rag_gate_blocks_ungrounded_answer(harness: Harness) -> None:
    if not harness.container.adapters.rag.status().available:
        pytest.skip("rag-grounding-gate is not installed")
    harness.upstream.reply = "Revenue grew 99% in 2025 [1]."
    response = await harness.chat(
        "What was the revenue growth?",
        metadata={"rag_chunks": ["Revenue grew 10% in 2025 [1]."]},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "grounding_failed"
    assert body["error"]["compliance"]["rag"]["passed"] is False
    assert "99%" in body["error"]["compliance"]["rag"]["ungrounded_numbers"]


async def test_upstream_failure_returns_localized_error(harness: Harness) -> None:
    harness.upstream.status_code = 503
    response = await harness.chat("Hello", metadata={"locale": "en"})
    assert response.status_code == 502
    body = response.json()
    assert body["error"]["code"] == "upstream_failed"
    assert "upstream" in body["error"]["message"].lower()


async def test_streaming_returns_sse(harness: Harness) -> None:
    response = await harness.chat("Hello", stream=True, metadata={"locale": "en"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")


async def test_adapter_unavailable_fails_closed(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"adapters": {"pii": {"region": "MARS", "fail_mode": "closed"}}})
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://harness.test") as client,
    ):
        response = await client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Hello there"}], "metadata": {"locale": "en"}},
        )
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "adapter_unavailable"
    assert body["error"]["compliance"]["adapter"] == "pii"
    assert upstream.requests == []

    health = await _health(settings)
    pii_status = next(entry for entry in health["adapters"] if entry["name"] == "pii")
    assert pii_status["installed"] is True
    assert pii_status["available"] is False


async def test_adapter_unavailable_fails_open(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"adapters": {"pii": {"region": "MARS", "fail_mode": "open"}}})
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://harness.test") as client,
    ):
        response = await client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Hello there"}]},
        )
    assert response.status_code == 200, response.text
    compliance = response.json()["compliance"]
    assert compliance["pii_redaction_count"] == 0
    assert any(warning.startswith("pii:") for warning in compliance["adapter_warnings"])


async def test_cors_preflight_allows_web_console_origin(harness: Harness) -> None:
    response = await harness.client.options(
        "/api/v1/chat/completions",
        headers={
            "origin": "http://localhost:5173",
            "access-control-request-method": "POST",
            "access-control-request-headers": "content-type,x-ai-purpose",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

    actual = await harness.client.get("/api/v1/health", headers={"origin": "http://localhost:5173"})
    assert actual.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "x-ai-risk-level" in actual.headers["access-control-expose-headers"].lower()


async def test_cors_rejects_unknown_origin(harness: Harness) -> None:
    response = await harness.client.options(
        "/api/v1/chat/completions",
        headers={"origin": "https://evil.example", "access-control-request-method": "POST"},
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


async def test_audit_chain_detects_tampering_after_traffic(harness: Harness) -> None:
    await harness.chat("First request")
    await harness.chat("Second request")
    harness.upstream.reply = "Third reply"
    await harness.chat("Third request")

    verify = await harness.client.get("/api/v1/audit/verify")
    verification = verify.json()
    assert verification["valid"] is True
    assert verification["event_count"] == 3

    from sqlalchemy import update

    from compliance_harness.db.tables import AuditEvent

    async with harness.container.database.session_factory() as session:
        await session.execute(update(AuditEvent).where(AuditEvent.seq == 2).values(payload={"tampered": True}))
        await session.commit()
    tampered = await harness.client.get("/api/v1/audit/verify")
    body = tampered.json()
    assert body["valid"] is False
    assert body["broken_at_seq"] == 2


# The synchronous FastAPI TestClient currently emits a third-party StarletteDeprecationWarning about
# httpx; it is tracked upstream and filtered for this single SDK roundtrip test.
@pytest.mark.filterwarnings("ignore:Using .httpx. with .starlette.testclient. is deprecated")
def test_sdk_roundtrip(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    settings = make_settings(tmp_path)
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    with TestClient(app) as client:
        gateway = ComplianceGateway("http://testserver", client=client)
        health = gateway.health()
        assert health["status"] == "ok"
        reply = gateway.chat(
            [{"role": "user", "content": "Hello from the SDK"}],
            purpose_id="internal_knowledge_assistant",
            locale="en",
        )
        assert reply["compliance"]["purpose_id"] == "internal_knowledge_assistant"
        assert reply["choices"][0]["message"]["content"] == upstream.reply
        assert gateway.verify_audit()["valid"] is True
        assert gateway.purposes("de")["locale"] == "de"


async def _health(settings) -> dict:
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://harness.test") as client,
    ):
        response = await client.get("/api/v1/health")
    return response.json()
