from __future__ import annotations

import asyncio
import io
import json
import zipfile
from pathlib import Path

from sqlalchemy import update

from compliance_harness.db.tables import AuditEvent
from compliance_harness.services.evidence import verify_evidence_bundle
from tests.conftest import make_settings, running_harness

SIGNING_KEY = "e2e-audit-signing-key"


def _sse_content(text: str) -> str:
    parts: list[str] = []
    for line in text.splitlines():
        if not line.startswith("data: "):
            continue
        data = line[6:].strip()
        if data == "[DONE]":
            continue
        event = json.loads(data)
        if "compliance" in event:
            continue
        for choice in event.get("choices", []):
            parts.append(choice.get("delta", {}).get("content", ""))
    return "".join(parts)


async def test_v1_full_enterprise_journey(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", SIGNING_KEY)
    settings = make_settings(
        tmp_path,
        {
            "auth": {"mode": "required"},
            "rate_limit": {"enabled": True, "requests_per_minute": 600, "burst": 100},
        },
    )
    async with running_harness(settings) as harness:
        acme_admin_rec, acme_admin = await harness.container.api_keys.create_key(
            tenant_id="acme", role="admin", name="acme-admin"
        )
        _rec, acme_client = await harness.container.api_keys.create_key(
            tenant_id="acme", role="client", name="acme-client"
        )
        _rec, acme_reviewer = await harness.container.api_keys.create_key(
            tenant_id="acme", role="reviewer", name="acme-reviewer"
        )
        _rec, globex_admin = await harness.container.api_keys.create_key(
            tenant_id="globex", role="admin", name="globex-admin"
        )
        assert acme_admin_rec.tenant_id == "acme"

        admin_headers = {"x-api-key": acme_admin}
        client_headers = {"x-api-key": acme_client}
        reviewer_headers = {"x-api-key": acme_reviewer}
        globex_headers = {"x-api-key": globex_admin}

        # 1. Identity and tenant context.
        me = await harness.client.get("/api/v1/auth/me", headers=client_headers)
        assert me.status_code == 200
        assert me.json()["tenant_id"] == "acme"
        assert me.json()["role"] == "client"
        assert (await harness.client.get("/api/v1/auth/me")).status_code == 401

        # 2. Policy simulation is a dry run: no upstream call, no audit event.
        simulation = await harness.client.post(
            "/api/v1/policy/simulate",
            json={"prompt": "Rank candidates for our hiring decision: Alice, Bob.", "locale": "en"},
            headers=client_headers,
        )
        assert simulation.status_code == 200, simulation.text
        sim_body = simulation.json()
        assert sim_body["risk_level"] == "high_risk"
        assert sim_body["approval_required"] is True
        assert sim_body["blocked"] is False
        assert sim_body["recorded"] is False
        assert harness.upstream.requests == []
        assert (await harness.client.get("/api/v1/audit/verify", headers=admin_headers)).json()["event_count"] == 0

        # 3. Non-streaming chat with PII redaction and restoration.
        harness.upstream.reply = "We will reply to <EMAIL_1> shortly."
        chat = await harness.client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "Contact max.mustermann@example.com about invoice 42."}],
                "metadata": {"purpose_id": "customer_support", "locale": "en"},
            },
            headers=client_headers,
        )
        assert chat.status_code == 200, chat.text
        chat_body = chat.json()
        assert chat_body["choices"][0]["message"]["content"] == "We will reply to max.mustermann@example.com shortly."
        assert chat_body["compliance"]["pii_redaction_count"] == 1
        assert chat_body["compliance"]["pii_restored"] is True
        sent = harness.upstream.requests[-1]["messages"][0]["content"]
        assert "max.mustermann@example.com" not in sent
        assert "<EMAIL_1>" in sent

        # 4. Streaming chat restores a placeholder split across chunks.
        harness.upstream.stream_chunks = ["Streamed to <EMAI", "L_1> now."]
        stream = await harness.client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "Contact max.mustermann@example.com quickly."}],
                "metadata": {"locale": "en"},
                "stream": True,
            },
            headers=client_headers,
        )
        assert stream.status_code == 200, stream.text
        assert stream.headers["content-type"].startswith("text/event-stream")
        assert _sse_content(stream.text) == "Streamed to max.mustermann@example.com now."
        assert (await harness.client.get("/api/v1/audit/verify", headers=admin_headers)).json()["event_count"] == 2

        # 5. HITL gate: high-risk chat opens a ticket, reviewer approves it through the queue API.
        pending = await harness.client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "Summarise this CV for screening."}],
                "metadata": {"purpose_id": "recruitment_screening"},
            },
            headers=client_headers,
        )
        assert pending.status_code == 202
        chat_ticket = pending.headers["x-ai-approval-id"]

        # Cross-tenant isolation: globex cannot see or decide the acme ticket.
        globex_list = await harness.client.get("/api/v1/approvals", headers=globex_headers)
        assert globex_list.json()["total"] == 0
        assert (
            await harness.client.get(f"/api/v1/approvals/{chat_ticket}", headers=globex_headers)
        ).status_code == 404
        assert (
            await harness.client.post(
                f"/api/v1/approvals/{chat_ticket}/approve",
                json={"reviewer_id": "mallory@example.com"},
                headers=globex_headers,
            )
        ).status_code == 404

        acme_ticket = await harness.client.get(f"/api/v1/approvals/{chat_ticket}", headers=reviewer_headers)
        assert acme_ticket.status_code == 200
        assert acme_ticket.json()["tenant_id"] == "acme"
        approve = await harness.client.post(
            f"/api/v1/approvals/{chat_ticket}/approve",
            json={"reviewer_id": "dpo@acme.example", "rationale": "Reviewed under Art. 14"},
            headers=reviewer_headers,
        )
        assert approve.status_code == 200, approve.text
        assert approve.json()["ticket"]["status"] == "approved"
        conflict = await harness.client.post(
            f"/api/v1/approvals/{chat_ticket}/approve",
            json={"reviewer_id": "dpo@acme.example"},
            headers=reviewer_headers,
        )
        assert conflict.status_code == 409

        # 6. Tool governance: destructive tool is blocked, email argument is redacted, ticket can be rejected.
        blocked_tool = await harness.client.post(
            "/api/v1/tools/evaluate",
            json={"tool": "delete_customer_records", "arguments": {"id": "42"}, "agent_role": "support-agent"},
            headers=client_headers,
        )
        assert blocked_tool.status_code == 200, blocked_tool.text
        assert blocked_tool.json()["decision"] == "BLOCK"

        pending_tool = await harness.client.post(
            "/api/v1/tools/evaluate",
            json={
                "tool": "refund_payment",
                "arguments": {"to": "max.mustermann@example.com", "amount": "42.00"},
                "agent_role": "support-agent",
                "purpose_id": "customer_support",
            },
            headers=client_headers,
        )
        assert pending_tool.status_code == 200, pending_tool.text
        tool_body = pending_tool.json()
        assert tool_body["decision"] == "REQUIRE_APPROVAL"
        assert "max.mustermann@example.com" not in json.dumps(tool_body["redacted_arguments"])
        tool_ticket = tool_body["ticket_id"]
        reject = await harness.client.post(
            f"/api/v1/approvals/{tool_ticket}/reject",
            json={"reviewer_id": "dpo@acme.example", "rationale": "Not needed for this ticket"},
            headers=reviewer_headers,
        )
        assert reject.status_code == 200
        assert reject.json()["ticket"]["status"] == "rejected"

        counts = (
            await harness.client.get("/api/v1/approvals", headers=admin_headers)
        ).json()["counts"]
        assert counts == {"pending": 0, "approved": 1, "rejected": 1}

        # 7. Signed evidence pack: tenant scoped, verifiable, tamper-evident.
        bundle_response = await harness.client.get("/api/v1/reports/bundle", headers=admin_headers)
        assert bundle_response.status_code == 200, bundle_response.text
        bundle_bytes = bundle_response.content
        manifest = json.loads(zipfile.ZipFile(io.BytesIO(bundle_bytes)).read("manifest.json"))
        assert manifest["tenant_id"] == "acme"
        assert manifest["signature"]["algorithm"] == "hmac-sha256"
        assert manifest["audit"]["valid"] is True
        assert manifest["hitl"] == {"pending": 0, "approved": 1, "rejected": 1}
        verification = verify_evidence_bundle(bundle_bytes, signing_key=SIGNING_KEY)
        assert verification["valid"] is True
        assert verification["signature"] == "valid"
        assert verify_evidence_bundle(bundle_bytes, signing_key="other-key")["signature"] == "invalid"

        globex_events = zipfile.ZipFile(io.BytesIO(bundle_bytes)).read("audit_chain.jsonl").decode().strip().splitlines()
        assert {json.loads(line)["tenant_id"] for line in globex_events} == {"acme"}

        globex_bundle = await harness.client.get("/api/v1/reports/bundle", headers=globex_headers)
        assert globex_bundle.status_code == 200
        globex_manifest = json.loads(zipfile.ZipFile(io.BytesIO(globex_bundle.content)).read("manifest.json"))
        assert globex_manifest["audit"]["tenant_event_count"] == 0

        # 8. Deliberate audit tampering is detected.
        async with harness.container.database.session_factory() as session:
            await session.execute(update(AuditEvent).where(AuditEvent.seq == 2).values(payload={"tampered": True}))
            await session.commit()
        tampered = await harness.client.get("/api/v1/audit/verify", headers=admin_headers)
        tampered_body = tampered.json()
        assert tampered_body["valid"] is False
        assert tampered_body["broken_at_seq"] == 2

        # Metrics remain available and free of payload content.
        metrics = await harness.client.get("/metrics", headers=admin_headers)
        assert metrics.status_code == 200
        assert "aih_http_requests_total" in metrics.text
        assert "max.mustermann@example.com" not in metrics.text
        assert "acme" not in metrics.text


async def test_v1_streaming_hitl_approval_journey(tmp_path: Path) -> None:
    """Streaming requests block on the Art. 14 gate before any SSE bytes are sent."""
    settings = make_settings(tmp_path, {"adapters": {"hitl": {"timeout_seconds": 3.0, "poll_seconds": 0.02}}})
    async with running_harness(settings) as harness:
        task = asyncio.create_task(
            harness.chat(
                "Rank these candidates for our hiring decision: Alice, Bob.",
                stream=True,
                metadata={"purpose_id": "recruitment_screening"},
            )
        )
        ticket_id = None
        for _ in range(200):
            page = await harness.client.get("/api/v1/approvals", params={"status": "pending"})
            tickets = page.json()["tickets"]
            if tickets:
                ticket_id = tickets[0]["id"]
                break
            await asyncio.sleep(0.02)
        assert ticket_id is not None
        response_pending = await harness.client.get(f"/api/v1/approvals/{ticket_id}")
        assert response_pending.status_code == 200
        approve = await harness.client.post(
            f"/api/v1/approvals/{ticket_id}/approve",
            json={"reviewer_id": "dpo@example.com", "rationale": "ok"},
        )
        assert approve.status_code == 200
        response = await task
        assert response.status_code == 200, response.text
        assert "data: [DONE]" in response.text
        assert _sse_content(response.text) == harness.upstream.reply
        assert harness.upstream.requests[-1]["stream"] is True
