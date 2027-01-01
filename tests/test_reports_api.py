from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from compliance_harness.main import create_app
from tests.conftest import REPO_ROOT, FakeUpstream, Harness, make_settings


async def test_inventory_json_reports_live_runtime_state(harness: Harness) -> None:
    await harness.chat("Rank candidates for our hiring decision: Alice, Bob.")
    response = await harness.client.get("/api/v1/reports/inventory")
    assert response.status_code == 200
    report = response.json()
    assert report["report"] == "inventory"
    assert report["policy_hash"] == harness.settings.policy_hash
    assert report["system"]["role"] == "provider"
    adapters = {entry["name"]: entry for entry in report["adapters"]}
    assert set(adapters) == {"pii", "rag", "hitl", "pqc", "edge"}
    assert adapters["pii"]["installed"] is True
    purpose_ids = {purpose["id"] for purpose in report["purposes"]}
    assert "recruitment_screening" in purpose_ids
    assert report["audit"]["valid"] is True
    assert report["audit"]["event_count"] == 1
    assert report["hitl"]["pending"] == 1


async def test_inventory_markdown_is_localized(harness: Harness) -> None:
    response = await harness.client.get(
        "/api/v1/reports/inventory", params={"format": "md", "locale": "de"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    text = response.text
    assert text.startswith("# KI-Systeminventar (Anhang IV)")
    assert harness.settings.policy_hash in text
    assert "| pii | llm-pii-shield |" in text
    assert "recruitment_screening" in text

    english = await harness.client.get(
        "/api/v1/reports/inventory", params={"format": "md"}, headers={"accept-language": "en"}
    )
    assert english.text.startswith("# AI System Inventory (Annex IV)")


async def test_audit_export_is_verifiable_and_hash_only(harness: Harness) -> None:
    await harness.chat("Hello from the audit export test")
    response = await harness.client.get("/api/v1/reports/audit-export")
    assert response.status_code == 200
    report = response.json()
    assert report["report"] == "audit_export"
    assert report["verification"]["valid"] is True
    assert report["total"] == 1
    assert report["events"][0]["event_type"] == "chat_completion"
    assert report["events"][0]["prev_hash"] == "0" * 64
    assert "prompt_sha256" in report["events"][0]["payload"]
    assert "prompt_content" not in report["events"][0]["payload"]
    assert "response_content" not in report["events"][0]["payload"]

    markdown = await harness.client.get(
        "/api/v1/reports/audit-export", params={"format": "md", "locale": "fr"}
    )
    assert markdown.status_code == 200
    assert markdown.text.startswith("# Export d'audit (chaîne de hachage)")
    assert "chat_completion" in markdown.text


async def test_audit_export_pagination_and_validation(harness: Harness) -> None:
    await harness.chat("First")
    await harness.chat("Second")
    page = await harness.client.get("/api/v1/reports/audit-export", params={"limit": 1, "offset": 1})
    body = page.json()
    assert body["total"] == 2
    assert len(body["events"]) == 1
    assert body["events"][0]["seq"] == 2
    assert body["verification"]["event_count"] == 2

    bad = await harness.client.get("/api/v1/reports/audit-export", params={"limit": 0})
    assert bad.status_code == 400


async def test_cbom_uses_real_pqc_adapter(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path,
        {"adapters": {"pqc": {"scan_root": str(REPO_ROOT / "src"), "ignore_dirs": ["__pycache__"]}}},
    )
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://harness.test") as client,
    ):
        response = await client.get("/api/v1/reports/cbom")
    if not settings.adapters.pqc.enabled or app.state.container.adapters.pqc.status().installed is False:
        pytest.skip("pqc-cbom-scan is not installed")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["bomFormat"] == "CycloneDX"
    assert body["metadata"]["tools"]["components"][0]["name"] == "pqc-cbom-scan"
    assert isinstance(body["components"], list)


async def test_cbom_returns_clean_501_when_adapter_disabled(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"adapters": {"pqc": {"enabled": False}}})
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://harness.test") as client,
    ):
        response = await client.get("/api/v1/reports/cbom", headers={"accept-language": "en"})
    assert response.status_code == 501
    body = response.json()
    assert body["error"]["code"] == "report_unavailable"
    assert "pqc-cbom-scan" in body["error"]["message"]
