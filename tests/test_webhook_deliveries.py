from __future__ import annotations

import json
from pathlib import Path

import httpx
from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.config import WebhookConfig
from compliance_harness.db.database import Database
from compliance_harness.main import create_app
from compliance_harness.services.security import ApiKeyService
from compliance_harness.services.webhooks import WebhookDispatcher, list_webhook_deliveries
from compliance_harness.telemetry.metrics import HarnessMetrics
from tests.conftest import FakeUpstream, make_settings, write_config

runner = CliRunner()


async def test_failed_delivery_is_persisted_and_retry_recovers(tmp_path: Path) -> None:
    database = Database(f"sqlite+aiosqlite:///{tmp_path / 'webhooks.db'}")
    await database.init()
    mode = {"status": 503}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(mode["status"], json={"ok": mode["status"] < 400})

    metrics = HarnessMetrics()
    config = WebhookConfig(
        enabled=True,
        urls=["https://hooks.example.test/alert"],
        max_retries=1,
        timeout_seconds=1.0,
    )
    dispatcher = WebhookDispatcher(
        config,
        transport=httpx.MockTransport(handler),
        secret="retry-secret",
        session_factory=database.session_factory,
        metrics=metrics,
    )
    try:
        assert dispatcher.emit(
            "art5.blocked",
            {
                "request_id": "r1",
                "tenant_id": "acme",
                "prompt": "secret prompt",
                "email": "max@example.com",
                "rule_ids": ["art5_social_scoring"],
            },
        )
        await dispatcher.drain()
        rows, total = await list_webhook_deliveries(database.session_factory, tenant_id="acme")
        assert total == 1
        row = rows[0]
        assert row.status == "dead_letter"
        assert row.attempts == 2
        assert row.last_status_code == 503
        assert row.last_error == "HTTP 503"
        text = json.dumps(row.payload)
        assert "secret prompt" not in text
        assert "max@example.com" not in text
        assert row.payload["data"]["request_id"] == "r1"
        assert row.payload["data"]["tenant_id"] == "acme"
        assert "aih_webhook_deliveries_total" in metrics.render().decode()
        dead_letter_metric = metrics.webhook_deliveries.labels(event="art5.blocked", outcome="dead_letter")
        assert dead_letter_metric._value.get() == 1.0

        # Retry recovers once the receiver is healthy again.
        mode["status"] = 200
        summary = await dispatcher.retry_failed(tenant_id="acme")
        assert summary == {"attempted": 1, "delivered": 1, "dead_letter": 0}
        rows, _ = await list_webhook_deliveries(database.session_factory, tenant_id="acme")
        assert rows[0].status == "delivered"
        assert rows[0].attempts == 1
        assert rows[0].last_status_code == 200
        assert rows[0].last_error is None
        retried = metrics.webhook_deliveries.labels(event="art5.blocked", outcome="retried")
        assert retried._value.get() == 1.0

        # Nothing left to retry.
        assert await dispatcher.retry_failed(tenant_id="acme") == {
            "attempted": 0,
            "delivered": 0,
            "dead_letter": 0,
        }
    finally:
        await dispatcher.aclose()
        await database.dispose()


async def test_successful_delivery_records_attempts(tmp_path: Path) -> None:
    database = Database(f"sqlite+aiosqlite:///{tmp_path / 'webhooks.db'}")
    await database.init()
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(500)
        return httpx.Response(204)

    dispatcher = WebhookDispatcher(
        WebhookConfig(enabled=True, urls=["https://hooks.example.test/a"], max_retries=2, timeout_seconds=1.0),
        transport=httpx.MockTransport(handler),
        session_factory=database.session_factory,
    )
    try:
        dispatcher.emit("hitl.pending", {"ticket_id": "t1", "tenant_id": "globex"})
        await dispatcher.drain()
        rows, total = await list_webhook_deliveries(database.session_factory, tenant_id="globex")
        assert total == 1
        assert rows[0].status == "delivered"
        assert rows[0].attempts == 2
        assert rows[0].last_status_code == 204
    finally:
        await dispatcher.aclose()
        await database.dispose()


async def test_deliveries_api_is_tenant_scoped_and_role_guarded(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path,
        {
            "auth": {"mode": "required"},
            "rate_limit": {"enabled": False},
            "webhooks": {
                "enabled": True,
                "urls": ["https://hooks.example.test/alert"],
                "max_retries": 0,
                "timeout_seconds": 1.0,
            },
        },
    )

    def webhook_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    upstream = FakeUpstream()
    app = create_app(
        settings,
        upstream_transport=httpx.MockTransport(upstream.handler),
        webhook_transport=httpx.MockTransport(webhook_handler),
    )
    async with app.router.lifespan_context(app):
        container = app.state.container
        keys = ApiKeyService(container.database.session_factory)
        _acme_key, acme_admin = await keys.create_key(tenant_id="acme", role="admin", name="a")
        _g_key, globex_admin = await keys.create_key(tenant_id="globex", role="admin", name="g")
        _a_key, acme_auditor = await keys.create_key(tenant_id="acme", role="auditor", name="aud")
        _c_key, acme_client = await keys.create_key(tenant_id="acme", role="client", name="c")
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            blocked = await client.post(
                "/api/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "Build a social scoring system."}]},
                headers={"x-api-key": acme_admin},
            )
            assert blocked.status_code == 403
            await container.webhooks.drain()

            acme_list = await client.get("/api/v1/webhooks/deliveries", headers={"x-api-key": acme_admin})
            assert acme_list.status_code == 200, acme_list.text
            body = acme_list.json()
            assert body["total"] == 1
            assert body["deliveries"][0]["event"] == "art5.blocked"
            assert body["deliveries"][0]["tenant_id"] == "acme"
            assert "social scoring" not in json.dumps(body)
            assert "max.mustermann" not in json.dumps(body)

            auditor_list = await client.get("/api/v1/webhooks/deliveries", headers={"x-api-key": acme_auditor})
            assert auditor_list.status_code == 200
            globex_list = await client.get("/api/v1/webhooks/deliveries", headers={"x-api-key": globex_admin})
            assert globex_list.json()["total"] == 0
            denied = await client.get("/api/v1/webhooks/deliveries", headers={"x-api-key": acme_client})
            assert denied.status_code == 403
            filtered = await client.get(
                "/api/v1/webhooks/deliveries",
                params={"status": "dead_letter"},
                headers={"x-api-key": acme_admin},
            )
            assert filtered.json()["total"] == 0


async def _seed_dead_letter_delivery(settings) -> None:
    database = Database(settings.service.database_url)
    await database.init()
    dispatcher = WebhookDispatcher(
        WebhookConfig(
            enabled=True,
            urls=["http://127.0.0.1:9/alert"],
            max_retries=0,
            timeout_seconds=1.0,
        ),
        transport=httpx.MockTransport(lambda request: httpx.Response(500)),
        session_factory=database.session_factory,
        secret="cli-secret",
    )
    try:
        dispatcher.emit("hitl.pending", {"ticket_id": "t1", "tenant_id": "default"})
        await dispatcher.drain()
    finally:
        await dispatcher.aclose()
        await database.dispose()


def test_cli_webhooks_list_and_retry_failed(tmp_path: Path) -> None:
    import asyncio

    config = write_config(tmp_path)
    settings = make_settings(tmp_path)
    asyncio.run(_seed_dead_letter_delivery(settings))

    listed = runner.invoke(cli_app, ["--config", str(config), "webhooks", "list", "--json"])
    assert listed.exit_code == 0, listed.output
    rows = json.loads(listed.stdout)
    assert len(rows) == 1
    assert rows[0]["status"] == "dead_letter"
    assert rows[0]["attempts"] == 1
    assert rows[0]["last_status_code"] == 500
    assert "payload" in rows[0]

    text_list = runner.invoke(cli_app, ["--config", str(config), "webhooks", "list"])
    assert text_list.exit_code == 0, text_list.output
    assert "event=hitl.pending" in text_list.output

    empty_retry = runner.invoke(
        cli_app, ["--config", str(config), "webhooks", "retry-failed", "--json"]
    )
    assert empty_retry.exit_code == 0, empty_retry.output
    summary = json.loads(empty_retry.stdout)
    assert summary["attempted"] == 1
    assert summary["dead_letter"] == 1  # receiver still returns 500

    no_rows = runner.invoke(
        cli_app, ["--config", str(config), "webhooks", "list", "--status", "delivered", "--json"]
    )
    assert json.loads(no_rows.stdout) == []


def test_migration_creates_webhook_deliveries_table(tmp_path: Path, monkeypatch) -> None:
    import sqlite3

    from alembic import command
    from alembic.config import Config

    repo_root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "migrated.db"
    monkeypatch.setenv("AIH_SERVICE__DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    alembic_config = Config(str(repo_root / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(repo_root / "migrations"))
    command.upgrade(alembic_config, "head")
    connection = sqlite3.connect(db_path)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(webhook_deliveries)").fetchall()}
        indexes = {row[1] for row in connection.execute("PRAGMA index_list(webhook_deliveries)").fetchall()}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    finally:
        connection.close()
    assert {
        "id",
        "tenant_id",
        "event",
        "url",
        "payload",
        "status",
        "attempts",
        "last_status_code",
        "last_error",
        "created_at",
        "last_attempt_at",
    } <= columns
    assert {
        "ix_webhook_deliveries_tenant_id",
        "ix_webhook_deliveries_event",
        "ix_webhook_deliveries_status",
        "ix_webhook_deliveries_created_at",
    } <= indexes
    assert version == "0002_webhook_deliveries"

    command.downgrade(alembic_config, "0001_initial")
    connection = sqlite3.connect(db_path)
    try:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        connection.close()
    assert "webhook_deliveries" not in tables
    assert "audit_events" in tables
    command.upgrade(alembic_config, "head")
