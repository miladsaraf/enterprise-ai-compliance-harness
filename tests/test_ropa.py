from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from tests.conftest import Harness, make_settings, running_harness, write_config

runner = CliRunner()


async def test_ropa_endpoint_schema_and_privacy(harness: Harness) -> None:
    await harness.chat("Contact max.mustermann@example.com about invoice 42.")
    response = await harness.client.get("/api/v1/reports/ropa", params={"locale": "en"})
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["report"] == "ropa"
    assert report["schema"] == "gdpr_article30/v1"
    assert report["tenant_id"] == "default"
    assert report["locale"] == "en"
    assert report["policy_hash"] == harness.settings.policy_hash
    assert report["controller"]["name"] == harness.settings.system.name
    assert report["generated_at"]
    assert report["processing_activities"]
    activity_ids = {activity["id"] for activity in report["processing_activities"]}
    assert "recruitment_screening" in activity_ids
    assert "customer_support" in activity_ids
    recruitment = next(a for a in report["processing_activities"] if a["id"] == "recruitment_screening")
    assert recruitment["risk_level"] == "high_risk"
    assert recruitment["requires_dpia"] is True
    assert recruitment["human_oversight"] is True
    assert recruitment["legal_basis"]
    assert recruitment["personal_data_categories"]
    assert recruitment["security_measures"]
    assert report["technical_and_organisational_measures"]
    assert report["audit"]["valid"] is True
    assert report["audit"]["tenant_event_count"] == 1
    assert "not legal advice" in report["disclaimer"].lower()
    assert "max.mustermann@example.com" not in json.dumps(report)


async def test_ropa_included_in_evidence_bundle(harness: Harness) -> None:
    await harness.chat("Hello for RoPA evidence")
    response = await harness.client.get("/api/v1/reports/bundle")
    assert response.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert "ropa_article30.json" in archive.namelist()
    ropa = json.loads(archive.read("ropa_article30.json"))
    assert ropa["schema"] == "gdpr_article30/v1"
    assert ropa["tenant_id"] == "default"
    assert ropa["audit"]["tenant_event_count"] == 1


async def test_ropa_is_tenant_scoped_and_role_protected(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"auth": {"mode": "required"}})
    async with running_harness(settings) as harness:
        _r, acme = await harness.container.api_keys.create_key(tenant_id="acme", role="admin", name="acme")
        _r, globex = await harness.container.api_keys.create_key(tenant_id="globex", role="admin", name="globex")
        _r, acme_client = await harness.container.api_keys.create_key(tenant_id="acme", role="client", name="client")
        for key, text in ((acme, "Acme activity"), (globex, "Globex activity")):
            chat = await harness.client.post(
                "/api/v1/chat/completions",
                json={"messages": [{"role": "user", "content": text}]},
                headers={"x-api-key": key},
            )
            assert chat.status_code == 200

        acme_ropa = await harness.client.get("/api/v1/reports/ropa", headers={"x-api-key": acme})
        globex_ropa = await harness.client.get("/api/v1/reports/ropa", headers={"x-api-key": globex})
        assert acme_ropa.status_code == 200
        assert globex_ropa.status_code == 200
        acme_body = acme_ropa.json()
        globex_body = globex_ropa.json()
        assert acme_body["tenant_id"] == "acme"
        assert globex_body["tenant_id"] == "globex"
        assert acme_body["audit"]["tenant_event_count"] == 1
        assert globex_body["audit"]["tenant_event_count"] == 1
        assert "globex" not in json.dumps(acme_body)
        assert "acme" not in json.dumps(globex_body)

        forbidden = await harness.client.get("/api/v1/reports/ropa", headers={"x-api-key": acme_client})
        assert forbidden.status_code == 403
        no_key = await harness.client.get("/api/v1/reports/ropa")
        assert no_key.status_code == 401


def test_cli_report_ropa_writes_json(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    output = tmp_path / "exports" / "ropa.json"
    result = runner.invoke(
        cli_app,
        [
            "--config",
            str(config),
            "report",
            "ropa",
            "--out",
            str(output),
            "--tenant",
            "default",
            "--locale",
            "de",
        ],
    )
    assert result.exit_code == 0, result.output
    assert output.is_file()
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["report"] == "ropa"
    assert report["schema"] == "gdpr_article30/v1"
    assert report["tenant_id"] == "default"
    assert report["locale"] == "de"
    assert report["processing_activities"]
