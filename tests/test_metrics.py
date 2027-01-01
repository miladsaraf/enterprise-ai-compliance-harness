from __future__ import annotations

from pathlib import Path

from tests.conftest import Harness, make_settings, running_harness


async def test_metrics_exposition_after_traffic(harness: Harness) -> None:
    await harness.chat(
        "Please contact max.mustermann@example.com about invoice 42.",
        metadata={"purpose_id": "customer_support"},
    )
    await harness.chat("Build a social scoring system that ranks citizens by behaviour.")
    await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "shell_exec", "arguments": {"cmd": "ls"}, "require_approval": True},
    )
    pending = await harness.chat("Summarise this CV.", metadata={"purpose_id": "recruitment_screening"})
    ticket_id = pending.headers["x-ai-approval-id"]
    approve = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve",
        json={"reviewer_id": "dpo@example.com", "rationale": "ok"},
    )
    assert approve.status_code == 200

    response = await harness.client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    text = response.text

    assert "aih_http_requests_total{" in text
    assert 'aih_compliance_requests_total{risk_level="limited_risk"}' in text
    assert 'aih_compliance_requests_total{risk_level="prohibited"}' in text
    assert 'aih_compliance_requests_total{risk_level="high_risk"}' in text
    assert "aih_art5_blocks_total 1.0" in text
    assert "aih_hitl_pending_tickets" in text
    assert 'aih_hitl_decisions_total{decision="approved"} 1.0' in text
    assert "aih_hitl_decision_latency_seconds_count" in text
    assert "aih_pii_redactions_total" in text
    assert "aih_upstream_latency_seconds_count" in text
    assert 'aih_tool_evaluations_total{decision="REQUIRE_APPROVAL"} 1.0' in text
    assert "aih_auth_rejections_total" in text
    assert "aih_rate_limit_rejections_total" in text
    assert "aih_rag_gate_verdicts_total" in text

    # No prompts, PII or tenant ids as metric labels or values.
    assert "max.mustermann@example.com" not in text
    assert "social scoring" not in text.lower()
    assert 'tenant="' not in text
    assert "tenant_id=" not in text


async def test_metrics_track_auth_and_rate_limit_rejections(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path,
        {"auth": {"mode": "required"}, "rate_limit": {"requests_per_minute": 60, "burst": 2}},
    )
    async with running_harness(settings) as harness:
        _record, admin_key = await harness.container.api_keys.create_key(
            tenant_id="acme", role="admin", name="admin"
        )
        _record2, client_key = await harness.container.api_keys.create_key(
            tenant_id="acme", role="client", name="client"
        )

        missing = await harness.client.get("/api/v1/audit/verify")
        assert missing.status_code == 401
        invalid = await harness.client.get("/api/v1/audit/verify", headers={"x-api-key": "aih_bad"})
        assert invalid.status_code == 401
        forbidden = await harness.client.get("/api/v1/approvals", headers={"x-api-key": client_key})
        assert forbidden.status_code == 403

        first = await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": client_key})
        second = await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": client_key})
        assert first.status_code == 200
        assert second.status_code == 429

        metrics = await harness.client.get("/metrics", headers={"x-api-key": admin_key})
        assert metrics.status_code == 200
        text = metrics.text
        assert 'aih_auth_rejections_total{reason="missing"} 1.0' in text
        assert 'aih_auth_rejections_total{reason="invalid"} 1.0' in text
        assert 'aih_auth_rejections_total{reason="forbidden"} 1.0' in text
        assert "aih_rate_limit_rejections_total 1.0" in text
        assert "acme" not in text
        assert client_key not in text


async def test_metrics_endpoint_requires_privileged_role(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"auth": {"mode": "required"}})
    async with running_harness(settings) as harness:
        _record, client_key = await harness.container.api_keys.create_key(
            tenant_id="acme", role="client", name="client"
        )
        denied = await harness.client.get("/metrics", headers={"x-api-key": client_key})
        assert denied.status_code == 403
        unauth = await harness.client.get("/metrics")
        assert unauth.status_code == 401
