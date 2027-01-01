from __future__ import annotations

import asyncio
import json
from pathlib import Path

from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.db.database import Database
from compliance_harness.services.security import ApiKeyService, hash_api_key
from tests.conftest import Harness, make_settings, running_harness, write_config

runner = CliRunner()

AUTH_REQUIRED = {"auth": {"mode": "required"}}


async def _create_key(harness: Harness, tenant_id: str, role: str, name: str = "test") -> str:
    _record, raw = await harness.container.api_keys.create_key(tenant_id=tenant_id, role=role, name=name)
    return raw


async def test_auth_required_rejects_missing_and_invalid_keys(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, AUTH_REQUIRED)
    async with running_harness(settings) as harness:
        health = await harness.client.get("/api/v1/health")
        assert health.status_code == 200

        missing = await harness.client.get("/api/v1/audit/verify", headers={"accept-language": "en"})
        assert missing.status_code == 401
        assert missing.headers["www-authenticate"] == "Bearer"
        assert missing.headers["x-content-type-options"] == "nosniff"
        assert missing.json()["error"]["code"] == "authentication_required"

        invalid = await harness.client.get("/api/v1/audit/verify", headers={"x-api-key": "aih_not-a-real-key"})
        assert invalid.status_code == 401
        assert invalid.json()["error"]["code"] == "authentication_required"

        admin_key = await _create_key(harness, "acme", "admin")
        by_header = await harness.client.get("/api/v1/audit/verify", headers={"x-api-key": admin_key})
        assert by_header.status_code == 200
        by_bearer = await harness.client.get("/api/v1/audit/verify", headers={"authorization": f"Bearer {admin_key}"})
        assert by_bearer.status_code == 200


async def test_api_keys_are_hashed_at_rest(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, AUTH_REQUIRED)
    async with running_harness(settings) as harness:
        raw = await _create_key(harness, "acme", "client", "ci")
        rows = await harness.container.api_keys.list_keys()
        assert len(rows) == 1
        assert rows[0].key_hash == hash_api_key(raw)
        assert raw not in rows[0].key_hash
        assert rows[0].key_prefix == raw[:12]


async def test_rbac_enforces_roles(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, AUTH_REQUIRED)
    async with running_harness(settings) as harness:
        admin = await _create_key(harness, "acme", "admin")
        reviewer = await _create_key(harness, "acme", "reviewer")
        auditor = await _create_key(harness, "acme", "auditor")
        client = await _create_key(harness, "acme", "client")

        # client may run chat/tools/policy simulation, not read approvals or reports.
        chat = await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Summarise this note."}]},
            headers={"x-api-key": client},
        )
        assert chat.status_code == 200
        tool = await harness.client.post(
            "/api/v1/tools/evaluate",
            json={"tool": "search", "arguments": {}},
            headers={"x-api-key": client},
        )
        assert tool.status_code == 200
        simulate = await harness.client.post(
            "/api/v1/policy/simulate",
            json={"prompt": "hello"},
            headers={"x-api-key": client},
        )
        assert simulate.status_code == 200
        denied_list = await harness.client.get(
            "/api/v1/approvals", headers={"x-api-key": client, "accept-language": "en"}
        )
        assert denied_list.status_code == 403
        assert denied_list.json()["error"]["code"] == "authorization_denied"
        assert "client" in denied_list.json()["error"]["message"]

        # auditor reads approvals, audit and reports, but cannot chat or decide.
        assert (await harness.client.get("/api/v1/approvals", headers={"x-api-key": auditor})).status_code == 200
        assert (await harness.client.get("/api/v1/audit/verify", headers={"x-api-key": auditor})).status_code == 200
        assert (await harness.client.get("/api/v1/reports/inventory", headers={"x-api-key": auditor})).status_code == 200
        assert (await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "hi"}]},
            headers={"x-api-key": auditor},
        )).status_code == 403

        # reviewer can decide tickets; open one via a high-risk purpose.
        pending = await harness.client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "Summarise this CV."}],
                "metadata": {"purpose_id": "recruitment_screening"},
            },
            headers={"x-api-key": client},
        )
        assert pending.status_code == 202
        ticket_id = pending.headers["x-ai-approval-id"]
        approve_with_auditor = await harness.client.post(
            f"/api/v1/approvals/{ticket_id}/approve",
            json={"reviewer_id": "auditor@example.com"},
            headers={"x-api-key": auditor},
        )
        assert approve_with_auditor.status_code == 403
        approve_with_reviewer = await harness.client.post(
            f"/api/v1/approvals/{ticket_id}/approve",
            json={"reviewer_id": "reviewer@example.com", "rationale": "ok"},
            headers={"x-api-key": reviewer},
        )
        assert approve_with_reviewer.status_code == 200

        # admin can use every surface.
        assert (await harness.client.get("/api/v1/approvals", headers={"x-api-key": admin})).status_code == 200
        assert (await harness.client.get("/metrics", headers={"x-api-key": admin})).status_code == 200
        assert (await harness.client.get("/metrics", headers={"x-api-key": client})).status_code == 403


async def test_tenant_isolation_across_approvals_audit_and_reports(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, AUTH_REQUIRED)
    async with running_harness(settings) as harness:
        acme_admin = await _create_key(harness, "acme", "admin")
        acme_client = await _create_key(harness, "acme", "client")
        globex_client = await _create_key(harness, "globex", "client")
        globex_admin = await _create_key(harness, "globex", "admin")

        # acme: one normal chat + one approval-pending chat (tenant ticket).
        ok = await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Hello from acme"}]},
            headers={"x-api-key": acme_client},
        )
        assert ok.status_code == 200
        pending = await harness.client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "Summarise this CV."}],
                "metadata": {"purpose_id": "recruitment_screening"},
            },
            headers={"x-api-key": acme_client},
        )
        assert pending.status_code == 202
        ticket_id = pending.headers["x-ai-approval-id"]

        # globex: one normal chat.
        globex_chat = await harness.client.post(
            "/api/v1/chat/completions",
            json={"messages": [{"role": "user", "content": "Hello from globex"}]},
            headers={"x-api-key": globex_client},
        )
        assert globex_chat.status_code == 200

        # Cross-tenant approval access returns 404 and lists stay scoped.
        acme_list = await harness.client.get("/api/v1/approvals", headers={"x-api-key": acme_admin})
        assert acme_list.json()["total"] == 1
        assert acme_list.json()["tickets"][0]["tenant_id"] == "acme"
        assert acme_list.json()["counts"]["pending"] == 1
        globex_list = await harness.client.get("/api/v1/approvals", headers={"x-api-key": globex_admin})
        assert globex_list.json()["total"] == 0
        assert globex_list.json()["counts"]["pending"] == 0
        cross_get = await harness.client.get(f"/api/v1/approvals/{ticket_id}", headers={"x-api-key": globex_admin})
        assert cross_get.status_code == 404
        cross_approve = await harness.client.post(
            f"/api/v1/approvals/{ticket_id}/approve",
            json={"reviewer_id": "mallory@example.com"},
            headers={"x-api-key": globex_admin},
        )
        assert cross_approve.status_code == 404

        # Audit export is tenant-scoped; global chain verification still passes.
        acme_export = await harness.client.get("/api/v1/reports/audit-export", headers={"x-api-key": acme_admin})
        globex_export = await harness.client.get("/api/v1/reports/audit-export", headers={"x-api-key": globex_admin})
        assert acme_export.json()["total"] == 2
        assert globex_export.json()["total"] == 1
        assert all(event["tenant_id"] == "acme" for event in acme_export.json()["events"])
        assert all(event["tenant_id"] == "globex" for event in globex_export.json()["events"])
        verification = await harness.client.get("/api/v1/audit/verify", headers={"x-api-key": globex_admin})
        assert verification.json()["valid"] is True
        assert verification.json()["event_count"] == 3

        # Inventory counts are tenant-scoped as well.
        acme_inventory = await harness.client.get("/api/v1/reports/inventory", headers={"x-api-key": acme_admin})
        globex_inventory = await harness.client.get("/api/v1/reports/inventory", headers={"x-api-key": globex_admin})
        assert acme_inventory.json()["tenant_id"] == "acme"
        assert acme_inventory.json()["hitl"]["pending"] == 1
        assert globex_inventory.json()["hitl"]["pending"] == 0

        # Tool tickets are tenant-scoped too.
        tool = await harness.client.post(
            "/api/v1/tools/evaluate",
            json={"tool": "shell_exec", "arguments": {"cmd": "ls"}, "require_approval": True},
            headers={"x-api-key": acme_client},
        )
        assert tool.status_code == 200
        acme_tickets = await harness.client.get("/api/v1/approvals", headers={"x-api-key": acme_admin})
        assert acme_tickets.json()["total"] == 2
        globex_tickets = await harness.client.get("/api/v1/approvals", headers={"x-api-key": globex_admin})
        assert globex_tickets.json()["total"] == 0


async def test_rate_limit_returns_429_with_retry_after(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"rate_limit": {"requests_per_minute": 60, "burst": 2}})
    async with running_harness(settings) as harness:
        first = await harness.client.get("/api/v1/register/purposes")
        second = await harness.client.get("/api/v1/register/purposes")
        third = await harness.client.get("/api/v1/register/purposes", headers={"accept-language": "en"})
        assert first.status_code == 200
        assert second.status_code == 200
        assert third.status_code == 429
        assert third.json()["error"]["code"] == "rate_limited"
        assert int(third.headers["retry-after"]) >= 1
        assert third.headers["x-content-type-options"] == "nosniff"
        # Health checks never consume the tenant budget.
        for _ in range(3):
            assert (await harness.client.get("/api/v1/health")).status_code == 200


async def test_rate_limit_is_per_tenant(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path, {"auth": {"mode": "required"}, "rate_limit": {"requests_per_minute": 60, "burst": 1}}
    )
    async with running_harness(settings) as harness:
        acme = await _create_key(harness, "acme", "client")
        globex = await _create_key(harness, "globex", "client")
        assert (await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": acme})).status_code == 200
        assert (await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": acme})).status_code == 429
        assert (await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": globex})).status_code == 200


async def test_security_headers_on_responses(harness: Harness) -> None:
    response = await harness.client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert "cross-origin-opener-policy" in response.headers


def test_cli_keys_create_list_revoke(tmp_path: Path) -> None:
    config = write_config(tmp_path, AUTH_REQUIRED)
    settings = make_settings(tmp_path, AUTH_REQUIRED)
    created = runner.invoke(
        cli_app,
        ["--config", str(config), "keys", "create", "--tenant", "acme", "--role", "admin", "--name", "ci-admin"],
    )
    assert created.exit_code == 0, created.output
    fields = {}
    for line in created.output.splitlines():
        if ": " in line:
            key, value = line.split(": ", 1)
            fields[key.strip()] = value.strip()
    raw_key = fields["key"]
    assert raw_key.startswith("aih_")
    key_id = fields["id"]
    assert fields["tenant"] == "acme"
    assert fields["role"] == "admin"

    listed = runner.invoke(cli_app, ["--config", str(config), "keys", "list", "--json"])
    assert listed.exit_code == 0, listed.output
    rows = json.loads(listed.output)
    assert len(rows) == 1
    assert rows[0]["id"] == key_id
    assert rows[0]["status"] == "active"
    assert raw_key not in listed.output

    bad_role = runner.invoke(cli_app, ["--config", str(config), "keys", "create", "--role", "root"])
    assert bad_role.exit_code == 1

    async def resolve(raw: str):
        database = Database(settings.service.database_url)
        await database.init()
        try:
            return await ApiKeyService(database.session_factory).resolve(raw)
        finally:
            await database.dispose()

    principal = asyncio.run(resolve(raw_key))
    assert principal is not None
    assert principal.tenant_id == "acme"
    assert principal.role == "admin"

    revoked = runner.invoke(cli_app, ["--config", str(config), "keys", "revoke", key_id])
    assert revoked.exit_code == 0, revoked.output
    assert "revoked:" in revoked.output

    listed_after = runner.invoke(cli_app, ["--config", str(config), "keys", "list", "--json"])
    rows_after = json.loads(listed_after.output)
    assert rows_after[0]["status"] == "revoked"
    assert asyncio.run(resolve(raw_key)) is None

    missing = runner.invoke(cli_app, ["--config", str(config), "keys", "revoke", "does-not-exist"])
    assert missing.exit_code == 1


async def test_invalid_or_revoked_key_is_rejected_even_when_auth_disabled(tmp_path: Path) -> None:
    # auth.mode=disabled keeps local development frictionless, but a presented bad key must never
    # silently fall back to the implicit default-tenant admin principal.
    settings = make_settings(tmp_path, {"auth": {"mode": "disabled"}})
    async with running_harness(settings) as harness:
        record, raw = await harness.container.api_keys.create_key(tenant_id="acme", role="admin", name="temp")
        valid = await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": raw})
        assert valid.status_code == 200

        revoked = await harness.container.api_keys.revoke(record.id, tenant_id="acme")
        assert revoked is not None and revoked.revoked_at is not None
        rejected = await harness.client.get(
            "/api/v1/register/purposes", headers={"x-api-key": raw, "accept-language": "en"}
        )
        assert rejected.status_code == 401
        assert rejected.json()["error"]["code"] == "authentication_required"

        invalid = await harness.client.get("/api/v1/register/purposes", headers={"x-api-key": "aih_unknown"})
        assert invalid.status_code == 401

        # Requests without a key still use the implicit default-tenant admin.
        anonymous = await harness.client.get("/api/v1/register/purposes")
        assert anonymous.status_code == 200


async def test_api_key_resolution_uses_constant_time_comparison(tmp_path: Path, monkeypatch) -> None:
    import compliance_harness.services.security as security_module

    settings = make_settings(tmp_path, AUTH_REQUIRED)
    async with running_harness(settings) as harness:
        raw = await _create_key(harness, "acme", "client")
        seen: list[tuple[str, str]] = []
        original = security_module.hmac.compare_digest

        def spy(left: str, right: str) -> bool:
            seen.append((left, right))
            return original(left, right)

        monkeypatch.setattr(security_module.hmac, "compare_digest", spy)
        principal = await harness.container.api_keys.resolve(raw)
        assert principal is not None
        assert principal.tenant_id == "acme"
        assert seen == [(hash_api_key(raw), hash_api_key(raw))]


async def test_audit_failure_response_does_not_echo_exception_text(harness: Harness) -> None:
    async def failing_append(*args, **kwargs):
        raise RuntimeError("sensitive raw prompt value")

    original = harness.container.audit.append
    harness.container.audit.append = failing_append  # type: ignore[method-assign]
    try:
        response = await harness.chat("hello", metadata={"locale": "en"})
    finally:
        harness.container.audit.append = original  # type: ignore[method-assign]
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "audit_failed"
    assert "sensitive raw prompt value" not in response.text
    assert response.json()["error"]["compliance"]["detail"] == "audit append failed"
