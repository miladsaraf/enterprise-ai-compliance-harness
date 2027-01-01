from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from compliance_harness.cli import app
from tests.conftest import write_config

runner = CliRunner()


def test_check_config_reports_hash_and_adapters(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "check-config"])
    assert result.exit_code == 0, result.output
    assert "policy_sha256:" in result.output
    assert "config: ok" in result.output
    for adapter in ("pii", "rag", "hitl", "pqc", "edge"):
        assert f"- {adapter}" in result.output


def test_check_config_missing_file_fails(tmp_path: Path) -> None:
    result = runner.invoke(app, ["--config", str(tmp_path / "missing.yaml"), "check-config"])
    assert result.exit_code == 1
    assert "error:" in result.output


def test_inspect_classifies_text(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "inspect", "Rank candidates for our hiring decision"])
    assert result.exit_code == 0, result.output
    assert "risk_level: high_risk" in result.output
    assert "annex3_employment" in result.output


def test_inspect_policy_json(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "inspect", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert len(payload["policy_hash"]) == 64
    assert "recruitment_screening" in payload["purposes"]
    assert {adapter["name"] for adapter in payload["adapters"]} == {"pii", "rag", "hitl", "pqc", "edge"}


def test_export_register_to_file(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    output = tmp_path / "exports" / "register.json"
    result = runner.invoke(
        app,
        ["--config", str(config), "export-register", "--output", str(output), "--locale", "en"],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["locale"] == "en"
    assert data["title"] == "Register of AI Purposes"
    recruitment = next(entry for entry in data["purposes"] if entry["id"] == "recruitment_screening")
    assert recruitment["requires_dpia"] is True
    assert recruitment["name"] == "Recruitment screening"


def test_audit_verify_on_fresh_database(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "audit", "verify", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["valid"] is True
    assert payload["event_count"] == 0
    assert payload["signature_mode"] == "sha256"


def test_report_inventory_json_and_markdown(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    json_result = runner.invoke(
        app, ["--config", str(config), "report", "inventory", "--locale", "en"]
    )
    assert json_result.exit_code == 0, json_result.output
    payload = json.loads(json_result.stdout)
    assert payload["report"] == "inventory"
    assert payload["audit"]["valid"] is True
    assert payload["hitl"] == {"pending": 0, "approved": 0, "rejected": 0}
    assert {adapter["name"] for adapter in payload["adapters"]} == {"pii", "rag", "hitl", "pqc", "edge"}

    markdown_path = tmp_path / "inventory.md"
    md_result = runner.invoke(
        app,
        [
            "--config",
            str(config),
            "report",
            "inventory",
            "--format",
            "md",
            "--locale",
            "de",
            "--output",
            str(markdown_path),
        ],
    )
    assert md_result.exit_code == 0, md_result.output
    markdown = markdown_path.read_text(encoding="utf-8")
    assert markdown.startswith("# KI-Systeminventar (Anhang IV)")
    assert payload["policy_hash"] in markdown


def test_report_audit_export(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "report", "audit-export"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["report"] == "audit_export"
    assert payload["verification"]["valid"] is True
    assert payload["total"] == 0

    md = runner.invoke(
        app, ["--config", str(config), "report", "audit-export", "--format", "md", "--locale", "fr"]
    )
    assert md.exit_code == 0, md.output
    assert md.stdout.startswith("# Export d'audit (chaîne de hachage)")


def test_report_cbom(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    output = tmp_path / "cbom.json"
    result = runner.invoke(
        app, ["--config", str(config), "report", "cbom", "--output", str(output)]
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["bomFormat"] == "CycloneDX"


def test_report_rejects_unknown_format(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    result = runner.invoke(app, ["--config", str(config), "report", "inventory", "--format", "xml"])
    assert result.exit_code == 1
    assert "error:" in result.output
