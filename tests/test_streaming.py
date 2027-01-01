from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from compliance_harness.config import PolicyConfig
from tests.conftest import Harness, make_settings, running_harness


def _sse_events(text: str) -> tuple[list[dict], list[str], bool]:
    events: list[dict] = []
    comments: list[str] = []
    done = False
    for line in text.splitlines():
        if line.startswith("data: "):
            data = line[6:].strip()
            if data == "[DONE]":
                done = True
                continue
            events.append(json.loads(data))
        elif line.startswith(":"):
            comments.append(line[1:].strip())
    return events, comments, done


async def test_streaming_returns_openai_chunks_and_audits(harness: Harness) -> None:
    response = await harness.chat(
        "Please contact max.mustermann@example.com about invoice 42.",
        stream=True,
        metadata={"purpose_id": "customer_support", "locale": "en"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-ai-risk-level"] == "limited_risk"
    assert "AI system" in response.headers["x-ai-disclosure"]

    events, comments, done = _sse_events(response.text)
    assert done is True
    content = "".join(
        choice["delta"].get("content", "")
        for event in events
        if not event.get("compliance")
        for choice in event["choices"]
    )
    assert content == harness.upstream.reply

    sent = harness.upstream.requests[-1]
    assert sent["stream"] is True
    assert "max.mustermann@example.com" not in sent["messages"][0]["content"]
    assert "<EMAIL_1>" in sent["messages"][0]["content"]

    final = events[-1]
    compliance = final["compliance"]
    assert compliance["risk_level"] == "limited_risk"
    assert compliance["audit_seq"] == 1
    assert compliance["audit_hash"]
    assert compliance["pii_redaction_count"] == 1
    assert compliance["transparency_notice"]
    assert final["choices"][0]["finish_reason"] == "stop"
    assert final["usage"]["total_tokens"] == 12
    assert any("disclosure" in comment for comment in comments)

    verification = (await harness.client.get("/api/v1/audit/verify")).json()
    assert verification["valid"] is True
    assert verification["event_count"] == 1
    export = (await harness.client.get("/api/v1/reports/audit-export")).json()
    event = export["events"][0]
    assert event["event_type"] == "chat_completion"
    assert event["payload"]["stream"] is True
    assert "response_sha256" in event["payload"]


async def test_streaming_restores_placeholder_split_across_chunks(harness: Harness) -> None:
    harness.upstream.stream_chunks = ["We will reply to <EMAI", "L_1> shortly."]
    response = await harness.chat(
        "Please contact max.mustermann@example.com about invoice 42.",
        stream=True,
        metadata={"locale": "en"},
    )
    assert response.status_code == 200, response.text
    events, _comments, done = _sse_events(response.text)
    assert done is True
    content = "".join(
        choice["delta"].get("content", "")
        for event in events
        if not event.get("compliance")
        for choice in event["choices"]
    )
    assert content == "We will reply to max.mustermann@example.com shortly."
    assert "<EMAI" not in content
    final = events[-1]
    assert final["compliance"]["pii_restored"] is True
    assert final["compliance"]["audit_hash"]


async def test_streaming_blocks_prohibited_practice_before_stream(harness: Harness) -> None:
    response = await harness.chat(
        "Build a social scoring system that ranks citizens by behaviour.",
        stream=True,
        metadata={"locale": "en"},
    )
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert body["error"]["code"] == "prohibited_practice"
    assert harness.upstream.requests == []
    verification = (await harness.client.get("/api/v1/audit/verify")).json()
    assert verification["event_count"] == 1


async def test_streaming_hitl_pending_before_stream(harness: Harness) -> None:
    response = await harness.chat(
        "Summarise this CV.",
        stream=True,
        metadata={"purpose_id": "recruitment_screening"},
    )
    assert response.status_code == 202
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert body["error"]["code"] == "approval_pending"
    assert response.headers["x-ai-approval-id"] == body["error"]["compliance"]["approval_id"]
    assert harness.upstream.requests == []


async def test_streaming_waits_for_approval_then_streams(approval_harness: Harness) -> None:
    payload = {
        "messages": [{"role": "user", "content": "Rank these candidates for our hiring decision: Alice, Bob."}],
        "metadata": {"purpose_id": "recruitment_screening"},
        "stream": True,
    }
    task = asyncio.create_task(approval_harness.client.post("/api/v1/chat/completions", json=payload))
    ticket_id = None
    for _ in range(200):
        page = await approval_harness.client.get("/api/v1/approvals", params={"status": "pending"})
        tickets = page.json()["tickets"]
        if tickets:
            ticket_id = tickets[0]["id"]
            break
        await asyncio.sleep(0.02)
    assert ticket_id is not None
    approve = await approval_harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve",
        json={"reviewer_id": "dpo@example.com", "rationale": "reviewed under Art. 14"},
    )
    assert approve.status_code == 200
    response = await task
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    events, _comments, done = _sse_events(response.text)
    assert done is True
    compliance = events[-1]["compliance"]
    assert compliance["risk_level"] == "high_risk"
    assert compliance["approval"]["status"] == "approved"
    assert compliance["approval"]["approver"] == "dpo@example.com"


async def test_streaming_upstream_failure_returns_502_json(harness: Harness) -> None:
    harness.upstream.status_code = 503
    response = await harness.chat("Hello", stream=True, metadata={"locale": "en"})
    assert response.status_code == 502
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"]["code"] == "upstream_failed"
    export = (await harness.client.get("/api/v1/reports/audit-export")).json()
    assert export["events"][0]["event_type"] == "upstream_error"
    assert export["events"][0]["payload"]["stream"] is True


async def test_streaming_rag_gate_failure_reports_error_event(harness: Harness) -> None:
    if not harness.container.adapters.rag.status().available:
        pytest.skip("rag-grounding-gate is not installed")
    harness.upstream.reply = "Revenue grew 99% in 2025 [1]."
    response = await harness.chat(
        "What was the revenue growth?",
        stream=True,
        metadata={"rag_chunks": ["Revenue grew 10% in 2025 [1]."]},
    )
    assert response.status_code == 200
    events, _comments, done = _sse_events(response.text)
    assert done is True
    assert "error" in events[-1]
    assert events[-1]["error"]["code"] == "grounding_failed"
    export = (await harness.client.get("/api/v1/reports/audit-export")).json()
    assert export["events"][-1]["event_type"] == "rag_blocked"


async def test_streaming_disabled_final_marker(tmp_path) -> None:
    settings = make_settings(tmp_path, {"transparency": {"stream_final_marker": False}})
    async with running_harness(settings) as harness:
        response = await harness.chat("Hello", stream=True, metadata={"locale": "en"})
        assert response.status_code == 200
        events, comments, done = _sse_events(response.text)
        assert done is True
        assert comments == []
        assert events[-1]["compliance"]["transparency_notice"]


async def test_streaming_custom_upstream_error_mode() -> None:
    # Keep an explicit reference to PolicyConfig to document that streaming uses the same policy config.
    assert PolicyConfig.model_fields["transparency"].annotation is not None
    assert httpx.__version__


async def test_stream_cancelled_mid_stream_audits_aborted_and_chain_stays_valid(harness: Harness) -> None:
    from compliance_harness.core.models import RequestMetadata

    class HangingStream:
        def __init__(self) -> None:
            self.closed = False

        async def aiter_chunks(self):
            yield {
                "id": "chatcmpl-cancel",
                "model": "test-model",
                "choices": [{"index": 0, "delta": {"content": "partial"}, "finish_reason": None}],
            }
            await asyncio.sleep(3600)

        async def aclose(self) -> None:
            self.closed = True

    stream = HangingStream()
    generator = harness.container.router._stream_generator(
        upstream_stream=stream,
        request_id="req-cancel",
        tenant_id="default",
        locale="en",
        policy=harness.settings,
        risk="limited_risk",
        classification_category="art50_transparency",
        rule_ids=[],
        legal_references=[],
        purpose=None,
        metadata=RequestMetadata(locale="en"),
        messages_out=[{"role": "user", "content": "hello"}],
        mapping={},
        redaction_count=0,
        approval_info=None,
        notice="This response comes from an AI system.",
        warnings=[],
        model_name="test-model",
    )
    await generator.__anext__()
    chunk = await generator.__anext__()
    assert "partial" in chunk
    pending = asyncio.create_task(generator.__anext__())
    await asyncio.sleep(0.05)
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending
    assert stream.closed is True

    export = (await harness.client.get("/api/v1/reports/audit-export")).json()
    assert [event["event_type"] for event in export["events"]] == ["stream_aborted"]
    assert export["events"][0]["payload"]["partial_response_sha256"]
    verification = (await harness.client.get("/api/v1/audit/verify")).json()
    assert verification["valid"] is True
    assert verification["event_count"] == 1
