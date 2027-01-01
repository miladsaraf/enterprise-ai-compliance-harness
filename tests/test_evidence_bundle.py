from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.services.evidence import BUNDLE_FILES, verify_evidence_bundle
from tests.conftest import Harness, make_settings, running_harness, write_config

runner = CliRunner()


async def test_evidence_bundle_contains_all_sections_and_verifies(harness: Harness) -> None:
    await harness.chat("Hello for the evidence pack", metadata={"locale": "en"})
    response = await harness.client.get("/api/v1/reports/bundle", params={"locale": "en"})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert "compliance-evidence-default-" in response.headers["content-disposition"]

    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    assert names == set(BUNDLE_FILES)

    manifest = json.loads(archive.read("manifest.json"))
    assert manifest["schema_version"] == "1.0"
    assert manifest["tenant_id"] == "default"
    assert manifest["policy_sha256"] == harness.settings.policy_hash
    assert manifest["audit"]["valid"] is True
    assert manifest["audit"]["event_count"] == 1
    assert manifest["signature"] is None
    assert set(manifest["files"]) == set(BUNDLE_FILES) - {"manifest.json"}

    annex = archive.read("annex_iv_technical_doc.md").decode("utf-8")
    assert harness.settings.policy_hash in annex
    assert "Art. 14" in annex
    assert "llm-pii-shield" in annex

    register = json.loads(archive.read("art49_register.json"))
    assert any(entry["id"] == "recruitment_screening" for entry in register["purposes"])

    chain_lines = archive.read("audit_chain.jsonl").decode("utf-8").strip().splitlines()
    assert len(chain_lines) == 1
    assert json.loads(chain_lines[0])["event_type"] == "chat_completion"

    verification = json.loads(archive.read("audit_verification.json"))
    assert verification["verification"]["valid"] is True
    assert verification["tenant_event_count"] == 1

    cbom = json.loads(archive.read("cbom_cyclonedx.json"))
    assert cbom.get("bomFormat") == "CycloneDX" or cbom.get("status") == "unavailable"

    assert "Art. 27" in archive.read("fria_checklist_template.md").decode("utf-8")
    disclaimer = archive.read("DISCLAIMER.md").decode("utf-8")
    assert "not" in disclaimer.lower() and "legal advice" in disclaimer.lower()

    result = verify_evidence_bundle(response.content)
    assert result["valid"] is True
    assert result["missing"] == []
    assert result["mismatched"] == []
    assert result["unlisted"] == []
    assert result["signature"] == "not_present"
    assert set(result["files_verified"]) == set(BUNDLE_FILES) - {"manifest.json"}


async def test_evidence_bundle_is_tenant_scoped(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"auth": {"mode": "required"}})
    async with running_harness(settings) as harness:
        _r1, acme = await harness.container.api_keys.create_key(tenant_id="acme", role="admin", name="acme")
        _r2, globex = await harness.container.api_keys.create_key(tenant_id="globex", role="admin", name="globex")
        chat = await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Acme only evidence"}]},
            headers={"x-api-key": acme},
        )
        assert chat.status_code == 200
        globex_chat = await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Globex evidence"}]},
            headers={"x-api-key": globex},
        )
        assert globex_chat.status_code == 200

        acme_bundle = await harness.client.get("/api/v1/reports/bundle", headers={"x-api-key": acme})
        globex_bundle = await harness.client.get("/api/v1/reports/bundle", headers={"x-api-key": globex})
        assert acme_bundle.status_code == 200
        assert globex_bundle.status_code == 200
        acme_manifest = json.loads(zipfile.ZipFile(io.BytesIO(acme_bundle.content)).read("manifest.json"))
        globex_manifest = json.loads(zipfile.ZipFile(io.BytesIO(globex_bundle.content)).read("manifest.json"))
        assert acme_manifest["tenant_id"] == "acme"
        assert globex_manifest["tenant_id"] == "globex"
        assert acme_manifest["audit"]["tenant_event_count"] == 1
        assert globex_manifest["audit"]["tenant_event_count"] == 1
        acme_lines = zipfile.ZipFile(io.BytesIO(acme_bundle.content)).read("audit_chain.jsonl").decode().strip().splitlines()
        assert [json.loads(line)["tenant_id"] for line in acme_lines] == ["acme"]


async def test_signed_bundle_verifies_with_key_and_fails_with_wrong_key(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", "bundle-signing-secret")
    settings = make_settings(tmp_path)
    async with running_harness(settings) as harness:
        await harness.chat("Signed evidence")
        response = await harness.client.get("/api/v1/reports/bundle")
        assert response.status_code == 200
        manifest = json.loads(zipfile.ZipFile(io.BytesIO(response.content)).read("manifest.json"))
        assert manifest["signature"]["algorithm"] == "hmac-sha256"
        assert len(manifest["signature"]["value"]) == 64

        verified = verify_evidence_bundle(response.content, signing_key="bundle-signing-secret")
        assert verified["valid"] is True
        assert verified["signature"] == "valid"
        assert verified["signature_mode"] == "hmac-sha256"

        wrong = verify_evidence_bundle(response.content, signing_key="wrong-secret")
        assert wrong["valid"] is False
        assert wrong["signature"] == "invalid"

        not_checked = verify_evidence_bundle(response.content)
        assert not_checked["valid"] is True
        assert not_checked["signature"] == "not_checked"


async def test_tampered_bundle_fails_verification(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/reports/bundle")
    original = zipfile.ZipFile(io.BytesIO(response.content))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as tampered:
        for name in original.namelist():
            data = original.read(name)
            if name == "annex_iv_technical_doc.md":
                data = data + b"\nTAMPERED\n"
            tampered.writestr(name, data)
    result = verify_evidence_bundle(buffer.getvalue())
    assert result["valid"] is False
    assert "annex_iv_technical_doc.md" in result["mismatched"]

    broken = verify_evidence_bundle(b"not a zip")
    assert broken["valid"] is False
    assert broken["errors"]


def test_cli_bundle_and_verify_bundle(tmp_path: Path) -> None:
    config = write_config(tmp_path)
    out = tmp_path / "exports" / "evidence.zip"
    built = runner.invoke(cli_app, ["--config", str(config), "report", "bundle", "--out", str(out)])
    assert built.exit_code == 0, built.output
    assert out.is_file()
    assert "wrote" in built.output

    verified = runner.invoke(
        cli_app, ["--config", str(config), "report", "verify-bundle", str(out), "--json"]
    )
    assert verified.exit_code == 0, verified.output
    payload = json.loads(verified.stdout)
    assert payload["valid"] is True
    assert len(payload["files_verified"]) == len(BUNDLE_FILES) - 1

    human = runner.invoke(cli_app, ["--config", str(config), "report", "verify-bundle", str(out)])
    assert human.exit_code == 0, human.output
    assert "bundle: valid" in human.output
    assert "signature: not_present" in human.output

    missing = runner.invoke(
        cli_app, ["--config", str(config), "report", "verify-bundle", str(tmp_path / "missing.zip")]
    )
    assert missing.exit_code == 1

    out.write_bytes(b"corrupted")
    corrupted = runner.invoke(cli_app, ["--config", str(config), "report", "verify-bundle", str(out)])
    assert corrupted.exit_code == 1


async def test_bundle_honest_cbom_status_when_pqc_disabled(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"adapters": {"pqc": {"enabled": False}}})
    async with running_harness(settings) as harness:
        response = await harness.client.get("/api/v1/reports/bundle")
        assert response.status_code == 200
        cbom = json.loads(zipfile.ZipFile(io.BytesIO(response.content)).read("cbom_cyclonedx.json"))
        assert cbom["status"] == "unavailable"
        assert "not installed or disabled" in cbom["note"]


async def test_auth_me_returns_identity(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"auth": {"mode": "required"}})
    async with running_harness(settings) as harness:
        _r, key = await harness.container.api_keys.create_key(tenant_id="acme", role="auditor", name="auditor")
        me = await harness.client.get("/api/v1/auth/me", headers={"x-api-key": key})
        assert me.status_code == 200
        body = me.json()
        assert body["tenant_id"] == "acme"
        assert body["role"] == "auditor"
        assert body["auth_mode"] == "required"
        assert body["name"] == "auditor"
        unauth = await harness.client.get("/api/v1/auth/me")
        assert unauth.status_code == 401
        health = await harness.client.get("/api/v1/health")
        assert health.json()["auth_mode"] == "required"


def _rewrite_zip(original_bytes: bytes, *, extra_files: dict[str, bytes] | None = None, manifest_extra: dict | None = None) -> bytes:
    original = zipfile.ZipFile(io.BytesIO(original_bytes))
    manifest = json.loads(original.read("manifest.json"))
    if manifest_extra:
        manifest["files"].update(manifest_extra)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        for name in original.namelist():
            data = original.read(name)
            if name == "manifest.json":
                data = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
            target.writestr(name, data)
        for name, data in (extra_files or {}).items():
            target.writestr(name, data)
    return buffer.getvalue()


async def test_bundle_with_unlisted_file_is_invalid(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/reports/bundle")
    tampered = _rewrite_zip(response.content, extra_files={"extra.txt": b"sneaky"})
    result = verify_evidence_bundle(tampered)
    assert result["valid"] is False
    assert result["unlisted"] == ["extra.txt"]


async def test_bundle_rejects_path_traversal_and_unsafe_members(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/reports/bundle")
    traversal = _rewrite_zip(
        response.content,
        manifest_extra={"../evil.txt": {"sha256": "0" * 64, "size": 1}},
    )
    result = verify_evidence_bundle(traversal)
    assert result["valid"] is False
    assert "../evil.txt" in result["unsafe_paths"]
    assert any("unsafe path in manifest" in error for error in result["errors"])

    member = _rewrite_zip(response.content, extra_files={"../evil.txt": b"payload"})
    member_result = verify_evidence_bundle(member)
    assert member_result["valid"] is False
    assert "../evil.txt" in member_result["unsafe_paths"]
    assert any("unsafe path in archive" in error for error in member_result["errors"])

    absolute = _rewrite_zip(
        response.content,
        manifest_extra={"/etc/passwd": {"sha256": "0" * 64, "size": 1}},
    )
    assert verify_evidence_bundle(absolute)["valid"] is False
