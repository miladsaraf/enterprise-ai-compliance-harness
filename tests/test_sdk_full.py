from __future__ import annotations

import io
import zipfile
from pathlib import Path

import httpx
import pytest

from compliance_harness import AsyncComplianceGateway, ComplianceGateway, GatewayError
from compliance_harness.main import create_app
from tests.conftest import FakeUpstream, make_settings


def _build_app(tmp_path: Path):
    settings = make_settings(tmp_path)
    upstream = FakeUpstream()
    upstream.stream_chunks = ["Streamed ", "answer."]
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    return app, upstream


@pytest.mark.filterwarnings("ignore:Using .httpx. with .starlette.testclient. is deprecated")
def test_sync_sdk_full_surface(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    app, upstream = _build_app(tmp_path)
    with TestClient(app) as test_client:
        gateway = ComplianceGateway("http://testserver", client=test_client)
        try:
            assert gateway.health()["status"] == "ok"
            assert gateway.purposes("de")["locale"] == "de"

            reply = gateway.chat(
                [{"role": "user", "content": "Hello from the SDK"}],
                purpose_id="internal_knowledge_assistant",
                locale="en",
            )
            assert reply["compliance"]["purpose_id"] == "internal_knowledge_assistant"
            assert reply["choices"][0]["message"]["content"] == upstream.reply

            chunks = list(
                gateway.chat_stream(
                    [{"role": "user", "content": "Stream please"}],
                    locale="en",
                    model="test-model",
                )
            )
            text = "".join(
                choice.get("delta", {}).get("content", "")
                for chunk in chunks
                for choice in chunk.get("choices", [])
            )
            assert text == "Streamed answer."
            assert any("compliance" in chunk for chunk in chunks)

            simulated = gateway.simulate_policy(
                "Rank these candidates for our hiring decision: Alice, Bob.",
                locale="en",
                purpose_id="recruitment_screening",
            )
            assert simulated["risk_level"] == "high_risk"
            assert simulated["approval_required"] is True
            assert simulated["recorded"] is False

            tool = gateway.evaluate_tool(
                "delete_customer_records",
                {"id": "42"},
                agent_role="support-agent",
            )
            assert tool["decision"] == "BLOCK"

            pending_response = test_client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Summarise this CV."}],
                    "metadata": {"purpose_id": "recruitment_screening"},
                },
            )
            assert pending_response.status_code == 202
            ticket_id = pending_response.headers["x-ai-approval-id"]

            listed = gateway.list_approvals(status="pending")
            assert listed["counts"]["pending"] == 1
            assert listed["tickets"][0]["id"] == ticket_id
            assert gateway.get_approval(ticket_id)["id"] == ticket_id
            approved = gateway.approve(ticket_id, reviewer_id="dpo@example.com", rationale="Reviewed")
            assert approved["ticket"]["status"] == "approved"

            second = test_client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Summarise another CV."}],
                    "metadata": {"purpose_id": "recruitment_screening"},
                },
            )
            reject_id = second.headers["x-ai-approval-id"]
            rejected = gateway.reject(reject_id, reviewer_id="dpo@example.com", rationale="Not needed")
            assert rejected["ticket"]["status"] == "rejected"

            assert gateway.verify_audit()["valid"] is True
            checkpoint = gateway.audit_checkpoint()
            assert checkpoint["seq"] == checkpoint["event_count"]
            assert len(checkpoint["head_hash"]) == 64

            inventory = gateway.inventory_report(locale="en")
            assert inventory["report"] == "inventory"
            ropa = gateway.ropa_report(locale="en")
            assert ropa["report"] == "ropa"
            assert ropa["schema"] == "gdpr_article30/v1"

            bundle = gateway.download_evidence_bundle(locale="en")
            manifest = zipfile.ZipFile(io.BytesIO(bundle))
            assert "manifest.json" in manifest.namelist()

            with pytest.raises(GatewayError) as error:
                gateway.chat(
                    [{"role": "user", "content": "Hello"}],
                    purpose_id="does_not_exist",
                    locale="en",
                )
            assert error.value.status_code == 400
            assert error.value.payload["error"]["code"] == "purpose_unknown"

            with pytest.raises(GatewayError) as missing:
                gateway.get_approval("missing-ticket")
            assert missing.value.status_code == 404
            assert missing.value.payload["error"]["code"] == "approval_not_found"
        finally:
            gateway.close()


async def test_async_sdk_full_surface(tmp_path: Path) -> None:
    app, upstream = _build_app(tmp_path)
    async with app.router.lifespan_context(app):
        upstream.stream_chunks = ["Async ", "stream."]
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            gateway = AsyncComplianceGateway("http://harness.test", client=client)
            try:
                assert (await gateway.health())["status"] == "ok"
                assert (await gateway.purposes("fr"))["locale"] == "fr"

                reply = await gateway.chat(
                    [{"role": "user", "content": "Hello async"}],
                    purpose_id="internal_knowledge_assistant",
                    locale="en",
                )
                assert reply["choices"][0]["message"]["content"] == upstream.reply

                chunks = [
                    chunk
                    async for chunk in gateway.chat_stream(
                        [{"role": "user", "content": "Stream async"}],
                        locale="en",
                    )
                ]
                text = "".join(
                    choice.get("delta", {}).get("content", "")
                    for chunk in chunks
                    for choice in chunk.get("choices", [])
                )
                assert text == "Async stream."

                simulated = await gateway.simulate_policy(
                    "Assess this borrower for a credit score and loan approval decision.",
                    locale="en",
                )
                assert simulated["risk_level"] == "high_risk"

                tool = await gateway.evaluate_tool("search", {"q": "hello"})
                assert tool["decision"] == "ALLOW"

                pending = await client.post(
                    "/api/v1/chat/completions",
                    json={
                        "messages": [{"role": "user", "content": "Summarise this CV."}],
                        "metadata": {"purpose_id": "recruitment_screening"},
                    },
                )
                assert pending.status_code == 202
                ticket_id = pending.headers["x-ai-approval-id"]
                listed = await gateway.list_approvals(status="pending")
                assert listed["total"] == 1
                assert (await gateway.get_approval(ticket_id))["id"] == ticket_id
                decided = await gateway.approve(ticket_id, reviewer_id="dpo@example.com")
                assert decided["ticket"]["status"] == "approved"

                pending_two = await client.post(
                    "/api/v1/chat/completions",
                    json={
                        "messages": [{"role": "user", "content": "Summarise another CV."}],
                        "metadata": {"purpose_id": "recruitment_screening"},
                    },
                )
                reject_id = pending_two.headers["x-ai-approval-id"]
                rejected = await gateway.reject(
                    reject_id, reviewer_id="dpo@example.com", rationale="Rejected by reviewer"
                )
                assert rejected["ticket"]["status"] == "rejected"

                verification = await gateway.verify_audit()
                assert verification["valid"] is True
                checkpoint = await gateway.audit_checkpoint()
                assert checkpoint["seq"] == checkpoint["event_count"]
                assert checkpoint["policy_sha256"]

                inventory = await gateway.inventory_report(locale="en")
                assert inventory["report"] == "inventory"
                ropa = await gateway.ropa_report(locale="en")
                assert ropa["report"] == "ropa"
                bundle = await gateway.download_evidence_bundle()
                assert "manifest.json" in zipfile.ZipFile(io.BytesIO(bundle)).namelist()

                with pytest.raises(GatewayError) as error:
                    await gateway.chat(
                        [{"role": "user", "content": "Hello"}],
                        purpose_id="does_not_exist",
                        locale="en",
                    )
                assert error.value.status_code == 400
                assert error.value.payload["error"]["code"] == "purpose_unknown"

                with pytest.raises(GatewayError) as stream_error:
                    async for _chunk in gateway.chat_stream(
                        [{"role": "user", "content": "Hello"}],
                        purpose_id="does_not_exist",
                        locale="en",
                    ):
                        pass
                assert stream_error.value.status_code == 400
            finally:
                await gateway.aclose()


async def test_sdk_context_managers_close_cleanly(tmp_path: Path) -> None:
    app, _upstream = _build_app(tmp_path)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://harness.test"
        ) as client,
        AsyncComplianceGateway("http://harness.test", client=client) as gateway,
    ):
        assert (await gateway.verify_audit())["valid"] is True
