from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from sqlalchemy import delete, update
from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.db.database import Database
from compliance_harness.db.tables import AuditEvent
from compliance_harness.telemetry.audit import (
    AuditLog,
    sign_checkpoint,
    verify_audit_checkpoint,
)
from tests.conftest import make_settings, running_harness, write_config

runner = CliRunner()
SIGNING_KEY = "checkpoint-signing-key"


async def _make_log(tmp_path: Path, name: str = "audit.db", signing_key: str | None = None) -> tuple[Database, AuditLog]:
    database = Database(f"sqlite+aiosqlite:///{tmp_path / name}")
    await database.init()
    return database, AuditLog(database.session_factory, signing_key=signing_key)


async def test_checkpoint_verifies_against_unchanged_and_grown_chain(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path, signing_key=SIGNING_KEY)
    try:
        await log.append("chat_completion", {"step": 1})
        await log.append("chat_completion", {"step": 2})
        checkpoint = await log.checkpoint(policy_sha256="a" * 64)
        assert checkpoint["seq"] == 2
        assert checkpoint["event_count"] == 2
        assert len(checkpoint["head_hash"]) == 64
        assert checkpoint["signature_algorithm"] == "hmac-sha256"
        assert checkpoint["signature"] == sign_checkpoint(checkpoint, SIGNING_KEY)
        assert checkpoint["policy_sha256"] == "a" * 64
        assert checkpoint["timestamp"]

        verification = await log.verify()
        observed = {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
        }
        ok = verify_audit_checkpoint(checkpoint, observed=observed, signing_key=SIGNING_KEY)
        assert ok["valid"] is True
        assert ok["reason"] == "ok"
        assert ok["signature"] == "valid"

        # The chain grows past the anchored checkpoint: still valid.
        await log.append("chat_completion", {"step": 3})
        grown = await log.verify()
        grown_result = verify_audit_checkpoint(
            checkpoint,
            observed={"valid": grown.valid, "event_count": grown.event_count, "head_hash": grown.head_hash},
            signing_key=SIGNING_KEY,
        )
        assert grown_result["valid"] is True
        assert grown_result["observed"]["event_count"] == 3
    finally:
        await database.dispose()


async def test_checkpoint_detects_truncated_database(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path, signing_key=SIGNING_KEY)
    try:
        await log.append("chat_completion", {"step": 1})
        await log.append("chat_completion", {"step": 2})
        await log.append("chat_completion", {"step": 3})
        checkpoint = await log.checkpoint(policy_sha256="a" * 64)
        async with database.session_factory() as session:
            await session.execute(delete(AuditEvent).where(AuditEvent.seq == 3))
            await session.commit()
        verification = await log.verify()
        assert verification.valid is True
        result = verify_audit_checkpoint(
            checkpoint,
            observed={
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
            },
            signing_key=SIGNING_KEY,
        )
        assert result["valid"] is False
        assert "truncated" in result["reason"]
        assert result["observed"]["event_count"] == 2
        assert result["checkpoint"]["event_count"] == 3
    finally:
        await database.dispose()


async def test_checkpoint_detects_replaced_database_with_same_length(tmp_path: Path) -> None:
    original_db, original_log = await _make_log(tmp_path, name="original.db", signing_key=SIGNING_KEY)
    replacement_db, replacement_log = await _make_log(tmp_path, name="replacement.db", signing_key=SIGNING_KEY)
    try:
        await original_log.append("chat_completion", {"step": 1})
        await original_log.append("chat_completion", {"step": 2})
        checkpoint = await original_log.checkpoint(policy_sha256="a" * 64)

        await replacement_log.append("chat_completion", {"step": 10})
        await replacement_log.append("chat_completion", {"step": 20})
        verification = await replacement_log.verify()
        assert verification.valid is True
        assert verification.event_count == checkpoint["event_count"]
        result = verify_audit_checkpoint(
            checkpoint,
            observed={
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
            },
            signing_key=SIGNING_KEY,
        )
        assert result["valid"] is False
        assert "head mismatch" in result["reason"]
    finally:
        await original_db.dispose()
        await replacement_db.dispose()


async def test_checkpoint_signature_and_malformed_cases(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path, signing_key=SIGNING_KEY)
    try:
        await log.append("chat_completion", {"step": 1})
        checkpoint = await log.checkpoint(policy_sha256="b" * 64)
        verification = await log.verify()
        observed = {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
        }
        wrong_key = verify_audit_checkpoint(checkpoint, observed=observed, signing_key="other-key")
        assert wrong_key["valid"] is False
        assert wrong_key["signature"] == "invalid"
        assert "signature mismatch" in wrong_key["reason"]

        unchecked = verify_audit_checkpoint(checkpoint, observed=observed, signing_key=None)
        assert unchecked["valid"] is True
        assert unchecked["signature"] == "not_checked"

        tampered = dict(checkpoint)
        tampered["head_hash"] = "0" * 64
        tampered_result = verify_audit_checkpoint(tampered, observed=observed, signing_key=SIGNING_KEY)
        assert tampered_result["valid"] is False

        missing = verify_audit_checkpoint({"seq": 1}, observed=observed)
        assert missing["valid"] is False
        assert "missing field" in missing["reason"]

        invalid_chain = verify_audit_checkpoint(
            checkpoint,
            observed={"valid": False, "event_count": 1, "head_hash": checkpoint["head_hash"]},
            signing_key=SIGNING_KEY,
        )
        assert invalid_chain["valid"] is False
        assert "invalid" in invalid_chain["reason"]
    finally:
        await database.dispose()


async def test_unsigned_checkpoint_has_no_signature(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        await log.append("chat_completion", {"step": 1})
        checkpoint = await log.checkpoint(policy_sha256="c" * 64)
        assert checkpoint["signature"] is None
        assert checkpoint["signature_algorithm"] is None
        assert checkpoint["signature_mode"] == "sha256"
        verification = await log.verify()
        result = verify_audit_checkpoint(
            checkpoint,
            observed={
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
            },
        )
        assert result["valid"] is True
        assert result["signature"] == "not_present"
    finally:
        await database.dispose()


async def test_checkpoint_endpoint_returns_signed_fields(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", SIGNING_KEY)
    settings = make_settings(tmp_path)
    async with running_harness(settings) as harness:
        await harness.chat("Hello there", metadata={"locale": "en"})
        response = await harness.client.get("/api/v1/audit/checkpoint")
    assert response.status_code == 200
    body = response.json()
    assert body["seq"] == body["event_count"] == 1
    assert len(body["head_hash"]) == 64
    assert body["policy_sha256"] == settings.policy_hash
    assert body["signature_algorithm"] == "hmac-sha256"
    assert body["signature_mode"] == "hmac-sha256"
    assert body["signature"] == sign_checkpoint(body, SIGNING_KEY)
    assert body["timestamp"]


def test_cli_checkpoint_and_verify_checkpoint_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", SIGNING_KEY)
    config = write_config(tmp_path)
    checkpoint_path = tmp_path / "checkpoint.json"

    created = runner.invoke(cli_app, ["--config", str(config), "audit", "checkpoint", "--out", str(checkpoint_path)])
    assert created.exit_code == 0, created.output
    assert "signature=hmac-sha256" in created.output
    data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    assert data["seq"] == 0
    assert data["signature"]

    verified = runner.invoke(
        cli_app, ["--config", str(config), "audit", "verify-checkpoint", str(checkpoint_path)]
    )
    assert verified.exit_code == 0, verified.output
    assert "checkpoint: valid" in verified.output
    assert "signature: valid" in verified.output

    missing = runner.invoke(
        cli_app, ["--config", str(config), "audit", "verify-checkpoint", str(tmp_path / "missing.json")]
    )
    assert missing.exit_code == 1


async def _prepare_truncated_checkpoint(tmp_path: Path, settings, checkpoint_path: Path) -> None:
    database, log = await _make_log_at(settings)
    try:
        await log.append("chat_completion", {"step": 1})
        await log.append("chat_completion", {"step": 2})
        checkpoint = await log.checkpoint(policy_sha256=settings.policy_hash)
        checkpoint_path.write_text(json.dumps(checkpoint), encoding="utf-8")
        async with database.session_factory() as session:
            await session.execute(delete(AuditEvent).where(AuditEvent.seq == 2))
            await session.commit()
    finally:
        await database.dispose()


def test_cli_verify_checkpoint_detects_truncation(tmp_path: Path, monkeypatch) -> None:
    import asyncio

    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", SIGNING_KEY)
    settings = make_settings(tmp_path)
    checkpoint_path = tmp_path / "cp.json"
    asyncio.run(_prepare_truncated_checkpoint(tmp_path, settings, checkpoint_path))
    config = write_config(tmp_path)
    result = runner.invoke(
        cli_app,
        ["--config", str(config), "audit", "verify-checkpoint", str(checkpoint_path), "--json"],
    )
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["valid"] is False
    assert "truncated" in payload["reason"]


async def _make_log_at(settings) -> tuple[Database, AuditLog]:
    database = Database(settings.service.database_url)
    await database.init()
    return database, AuditLog(database.session_factory, signing_key=settings.audit.signing_key, enabled=True)


async def test_cli_verify_checkpoint_against_bundle(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AIH_AUDIT_SIGNING_KEY", SIGNING_KEY)
    settings = make_settings(tmp_path)
    async with running_harness(settings) as harness:
        await harness.chat("Hello for bundle checkpoint", metadata={"locale": "en"})
        checkpoint = (await harness.client.get("/api/v1/audit/checkpoint")).json()
        bundle = await harness.client.get("/api/v1/reports/bundle")
        assert bundle.status_code == 200
        entry = json.loads(zipfile.ZipFile(io.BytesIO(bundle.content)).read("manifest.json"))
        observed = {
            "valid": entry["audit"]["valid"],
            "event_count": entry["audit"]["event_count"],
            "head_hash": entry["audit"]["head_hash"],
        }
        result = verify_audit_checkpoint(checkpoint, observed=observed, signing_key=SIGNING_KEY)
        assert result["valid"] is True

        # Simulate a bundle from another chain.
        tampered = dict(checkpoint)
        tampered["head_hash"] = "f" * 64
        bad = verify_audit_checkpoint(tampered, observed=observed, signing_key=SIGNING_KEY)
        assert bad["valid"] is False


async def test_checkpoint_reflects_tampering_as_invalid_chain(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        await log.append("chat_completion", {"step": 1})
        await log.append("chat_completion", {"step": 2})
        checkpoint = await log.checkpoint(policy_sha256="a" * 64)
        async with database.session_factory() as session:
            await session.execute(update(AuditEvent).where(AuditEvent.seq == 1).values(payload={"tampered": True}))
            await session.commit()
        verification = await log.verify()
        result = verify_audit_checkpoint(
            checkpoint,
            observed={
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
            },
        )
        assert result["valid"] is False
        assert "invalid" in result["reason"]
    finally:
        await database.dispose()
