from __future__ import annotations

import json
from pathlib import Path

import httpx
from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.demo import PACKAGED_CONFIG, build_demo_settings, prepare_demo_app
from tests.conftest import REPO_ROOT

runner = CliRunner()


def test_packaged_default_config_matches_repo_config() -> None:
    assert PACKAGED_CONFIG.read_text(encoding="utf-8") == (REPO_ROOT / "config.yaml").read_text(encoding="utf-8")


def test_demo_command_is_registered() -> None:
    result = runner.invoke(cli_app, ["demo", "--help"])
    assert result.exit_code == 0, result.output
    assert "mock upstream" in result.output


async def test_demo_seeds_clean_sample_state_health_and_audit(tmp_path: Path) -> None:
    settings = build_demo_settings(config_path=REPO_ROOT / "config.yaml", data_dir=tmp_path / "demo")
    app, summary = await prepare_demo_app(settings)
    assert summary["audit_valid"] == 1
    assert summary["approved"] == 1
    assert summary["pending"] == 1
    assert summary["rejected"] == 1
    assert summary["audit_events"] >= 5

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://demo.test") as client:
            health = await client.get("/api/v1/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"
            assert health.json()["auth_mode"] == "disabled"

            verify = await client.get("/api/v1/audit/verify")
            assert verify.status_code == 200
            assert verify.json()["valid"] is True
            assert verify.json()["event_count"] == summary["audit_events"]

            console = await client.get("/console/")
            assert console.status_code == 200
            assert "text/html" in console.headers["content-type"]

            approvals = await client.get("/api/v1/approvals")
            assert approvals.status_code == 200
            assert approvals.json()["counts"] == {"pending": 1, "approved": 1, "rejected": 1}
            ticket_ids = {ticket["id"] for ticket in approvals.json()["tickets"]}
            assert ticket_ids == {"demo-approved-ticket", "demo-pending-ticket", "demo-rejected-ticket"}

            export = (await client.get("/api/v1/reports/audit-export", params={"limit": 100})).json()
            events = export["events"]
            event_types = {event["event_type"] for event in events}
            assert "policy_blocked" in event_types
            assert "chat_completion" in event_types
            assert "APPROVED" in event_types and "REJECTED" in event_types

            categories = {event["payload"].get("category") for event in events}
            assert "art50_synthetic_content" in categories

            container = app.state.container
            if container.adapters.pii.enabled and container.adapters.pii.status().available:
                assert any(event["payload"].get("pii_redaction_count", 0) >= 1 for event in events)
            if container.adapters.rag.enabled and container.adapters.rag.status().available:
                assert any(
                    event["event_type"] == "rag_blocked" or event["payload"].get("rag") is not None
                    for event in events
                )
            assert "max.mustermann@example.com" not in json.dumps(export)

    # A second start resets state instead of appending duplicate sample data.
    app2, summary2 = await prepare_demo_app(settings)
    assert summary2 == summary
    async with app2.router.lifespan_context(app2):
        transport = httpx.ASGITransport(app=app2)
        async with httpx.AsyncClient(transport=transport, base_url="http://demo.test") as client:
            approvals = await client.get("/api/v1/approvals")
            assert approvals.json()["total"] == 3
            verify = await client.get("/api/v1/audit/verify")
            assert verify.json()["event_count"] == summary["audit_events"]
