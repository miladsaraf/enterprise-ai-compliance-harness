from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config

from compliance_harness.db.database import Database
from tests.conftest import Harness, make_settings, running_harness

REPO_ROOT = Path(__file__).resolve().parents[1]


def _alembic_config() -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    return config


def _columns(db_path: Path, table: str) -> set[str]:
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    finally:
        connection.close()
    return {row[1] for row in rows}


def _indexes(db_path: Path, table: str) -> set[str]:
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(f"PRAGMA index_list({table})").fetchall()
    finally:
        connection.close()
    return {row[1] for row in rows}


def test_alembic_upgrade_head_on_fresh_sqlite_database(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "migrated.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    monkeypatch.setenv("AIH_SERVICE__DATABASE_URL", url)

    config = _alembic_config()
    command.upgrade(config, "head")

    connection = sqlite3.connect(db_path)
    try:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        connection.close()
    assert {"audit_events", "approval_tickets", "api_keys", "alembic_version"} <= tables

    assert {"tenant_id", "created_at", "risk_level", "seq"} <= _columns(db_path, "audit_events")
    assert {"tenant_id", "created_at", "status"} <= _columns(db_path, "approval_tickets")
    assert {"tenant_id", "key_hash", "role", "revoked_at"} <= _columns(db_path, "api_keys")

    assert "ix_audit_events_tenant_id" in _indexes(db_path, "audit_events")
    assert "ix_audit_events_created_at" in _indexes(db_path, "audit_events")
    assert "ix_audit_events_risk_level" in _indexes(db_path, "audit_events")
    assert "ix_audit_events_seq" in _indexes(db_path, "audit_events")
    assert "ix_approval_tickets_tenant_id" in _indexes(db_path, "approval_tickets")
    assert "ix_approval_tickets_status" in _indexes(db_path, "approval_tickets")
    assert "ix_approval_tickets_created_at" in _indexes(db_path, "approval_tickets")
    assert "ix_api_keys_key_hash" in _indexes(db_path, "api_keys")
    assert "ix_api_keys_tenant_id" in _indexes(db_path, "api_keys")

    # Downgrade and re-upgrade keeps the migration reversible.
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    assert {"tenant_id"} <= _columns(db_path, "audit_events")


async def test_runtime_works_on_migrated_database(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "runtime.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    monkeypatch.setenv("AIH_SERVICE__DATABASE_URL", url)
    await asyncio.to_thread(command.upgrade, _alembic_config(), "head")

    settings = make_settings(tmp_path, {"service": {"database_url": url}})
    async with running_harness(settings) as harness:
        chat = await harness.chat("Hello on a migrated schema", metadata={"locale": "en"})
        assert chat.status_code == 200, chat.text
        pending = await harness.chat("Summarise this CV.", metadata={"purpose_id": "recruitment_screening"})
        assert pending.status_code == 202
        ticket_id = pending.headers["x-ai-approval-id"]
        decision = await harness.client.post(
            f"/api/v1/approvals/{ticket_id}/approve",
            json={"reviewer_id": "dpo@example.com"},
        )
        assert decision.status_code == 200
        verify = await harness.client.get("/api/v1/audit/verify")
        assert verify.json()["valid"] is True
        assert verify.json()["event_count"] == 3
        row = await harness.client.post(
            "/api/v1/policy/simulate", json={"prompt": "x", "record_audit": True}
        )
        assert row.json()["recorded"] is True

    database = Database(url)
    await database.init()
    await database.dispose()
    assert isinstance(harness, Harness)
