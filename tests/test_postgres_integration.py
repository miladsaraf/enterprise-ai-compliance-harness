from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from compliance_harness.db.database import Database
from compliance_harness.telemetry.audit import AuditLog

POSTGRES_URL = os.environ.get("AIH_TEST_POSTGRES_URL")

pytestmark = pytest.mark.skipif(
    not POSTGRES_URL,
    reason="set AIH_TEST_POSTGRES_URL to a PostgreSQL 16 URL to run integration tests",
)


def _alembic_upgrade(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    repo_root = Path(__file__).resolve().parents[1]
    config = Config(str(repo_root / "alembic.ini"))
    config.set_main_option("script_location", str(repo_root / "migrations"))
    previous = os.environ.get("AIH_SERVICE__DATABASE_URL")
    os.environ["AIH_SERVICE__DATABASE_URL"] = url
    try:
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("AIH_SERVICE__DATABASE_URL", None)
        else:
            os.environ["AIH_SERVICE__DATABASE_URL"] = previous


async def test_postgres_migration_and_concurrent_audit_chain() -> None:
    assert POSTGRES_URL is not None
    await asyncio.to_thread(_alembic_upgrade, POSTGRES_URL)
    database = Database(POSTGRES_URL)
    await database.init()
    try:
        async with database.session_factory() as session:
            from sqlalchemy import text

            await session.execute(text("DELETE FROM webhook_deliveries"))
            await session.execute(text("DELETE FROM approval_tickets"))
            await session.execute(text("DELETE FROM audit_events"))
            await session.commit()
        log = AuditLog(database.session_factory, signing_key="postgres-signing-key")
        records = await asyncio.gather(
            *(log.append("chat_completion", {"index": index}, request_id=f"pg-{index}") for index in range(20))
        )
        assert sorted(record.seq for record in records if record) == list(range(1, 21))
        verification = await log.verify()
        assert verification.valid is True
        assert verification.event_count == 20
        checkpoint = await log.checkpoint(policy_sha256="a" * 64)
        assert checkpoint["seq"] == 20
    finally:
        await database.dispose()


async def test_postgres_app_journey() -> None:
    from compliance_harness.config import PolicyConfig
    from compliance_harness.main import create_app
    from tests.conftest import REPO_ROOT

    assert POSTGRES_URL is not None
    await asyncio.to_thread(_alembic_upgrade, POSTGRES_URL)
    settings = PolicyConfig.load(
        REPO_ROOT / "config.yaml",
        {
            "service": {"database_url": POSTGRES_URL},
            "upstream": {"base_url": "http://upstream.test/v1", "default_model": "test-model"},
            "auth": {"mode": "required"},
            "rate_limit": {"enabled": False},
            "adapters": {
                "pqc": {"scan_root": str(REPO_ROOT / "src")},
                "hitl": {
                    "directory": "/tmp/aih-pg-approvals",
                    "audit_path": "/tmp/aih-pg-approvals/audit.jsonl",
                    # Keep the pending-approval path fast: the gateway returns 202 after this timeout.
                    "timeout_seconds": 1.0,
                    "poll_seconds": 0.05,
                },
            },
        },
    )
    from tests.conftest import FakeUpstream

    upstream = FakeUpstream()
    import httpx

    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with app.router.lifespan_context(app):
        container = app.state.container
        _record, admin = await container.api_keys.create_key(tenant_id="pg-acme", role="admin", name="pg-admin")
        async with container.database.session_factory() as session:
            from sqlalchemy import text

            await session.execute(text("DELETE FROM audit_events WHERE tenant_id = :tenant"), {"tenant": "pg-acme"})
            await session.execute(
                text("DELETE FROM approval_tickets WHERE tenant_id = :tenant"), {"tenant": "pg-acme"}
            )
            await session.commit()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://pg.test") as client:
            headers = {"x-api-key": admin}
            chat = await client.post(
                "/api/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "Hello on PostgreSQL"}]},
                headers=headers,
            )
            assert chat.status_code == 200, chat.text
            pending = await client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Summarise this CV."}],
                    "metadata": {"purpose_id": "recruitment_screening"},
                },
                headers=headers,
            )
            assert pending.status_code == 202
            ticket_id = pending.headers["x-ai-approval-id"]
            approve = await client.post(
                f"/api/v1/approvals/{ticket_id}/approve",
                json={"reviewer_id": "dpo@example.com", "rationale": "ok"},
                headers=headers,
            )
            assert approve.status_code == 200
            verify = await client.get("/api/v1/audit/verify", headers=headers)
            assert verify.json()["valid"] is True
            checkpoint = await client.get("/api/v1/audit/checkpoint", headers=headers)
            assert checkpoint.status_code == 200
            assert checkpoint.json()["seq"] == checkpoint.json()["event_count"]
            deliveries = await client.get("/api/v1/webhooks/deliveries", headers=headers)
            assert deliveries.status_code == 200
