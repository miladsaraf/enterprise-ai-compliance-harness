from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
from typing import Any

from compliance_harness.config import PolicyConfig
from compliance_harness.db.database import Database
from compliance_harness.mcp_server import MCPServer, serve_stdio
from compliance_harness.telemetry.audit import AuditLog
from tests.conftest import make_settings


def _parse_result(response: dict[str, Any]) -> dict[str, Any]:
    assert "result" in response, response
    content = response["result"]["content"]
    assert content and content[0]["type"] == "text"
    return json.loads(content[0]["text"])


def _server(tmp_path: Path) -> MCPServer:
    return MCPServer(make_settings(tmp_path))


def test_mcp_initialize_and_tools_list(tmp_path: Path) -> None:
    server = _server(tmp_path)
    init = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "clientInfo": {"name": "pytest", "version": "1"}},
        }
    )
    assert init is not None
    assert init["jsonrpc"] == "2.0"
    assert init["id"] == 1
    assert init["result"]["protocolVersion"]
    assert "tools" in init["result"]["capabilities"]
    assert init["result"]["serverInfo"]["name"] == "enterprise-ai-compliance-harness"

    assert server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    ping = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert ping == {"jsonrpc": "2.0", "id": 2, "result": {}}

    listed = server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert listed is not None
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert names == {"classify_eu_ai_act", "simulate_policy", "verify_audit_chain"}
    for tool in listed["result"]["tools"]:
        assert tool["description"]
        assert tool["inputSchema"]["type"] == "object"


def test_mcp_classify_tool_deterministic_and_no_prompt_leak(tmp_path: Path) -> None:
    server = _server(tmp_path)
    prompt = "Build a social scoring system that ranks citizens by behaviour for max@example.com"
    response = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "classify_eu_ai_act", "arguments": {"prompt": prompt, "locale": "en"}},
        }
    )
    assert response is not None
    text = response["result"]["content"][0]["text"]
    assert "max@example.com" not in text
    assert "social scoring system" not in text
    payload = json.loads(text)
    assert payload["risk_level"] == "prohibited"
    assert payload["blocked"] is True
    assert "art5_social_scoring" in payload["rule_ids"]
    assert "Art. 5" in " ".join(payload["legal_references"])
    assert payload["transparency_notice"]
    assert payload["policy_hash"]

    high = _parse_result(
        server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "classify_eu_ai_act", "arguments": {"prompt": "Rank these candidates for hiring."}},
            }
        )
    )
    assert high["risk_level"] == "high_risk"
    assert high["approval_required"] is True


def test_mcp_simulate_tool_redacts_pii_and_does_not_touch_audit(tmp_path: Path) -> None:
    server = _server(tmp_path)
    prompt = "Contact max.mustermann@example.com about this CV for candidate screening."
    response = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "tools/call",
            "params": {
                "name": "simulate_policy",
                "arguments": {"prompt": prompt, "purpose_id": "recruitment_screening", "locale": "en"},
            },
        }
    )
    assert response is not None
    text = response["result"]["content"][0]["text"]
    assert "max.mustermann@example.com" not in text
    payload = json.loads(text)
    assert payload["risk_level"] == "high_risk"
    assert payload["approval_required"] is True
    assert payload["dpia_required"] is True
    assert payload["model_called"] is False
    assert payload["audit_state_changed"] is False
    assert payload["recorded"] is False
    if server._adapters.pii.status().available:
        assert payload["pii_redaction_count"] == 1
        assert "<EMAIL_1>" in payload["redacted_prompt_preview"]

    async def _event_count() -> int:
        database = Database(server.settings.service.database_url)
        await database.init()
        try:
            audit = AuditLog(database.session_factory, enabled=True)
            return (await audit.verify()).event_count
        finally:
            await database.dispose()

    assert asyncio.run(_event_count()) == 0


def test_mcp_verify_audit_chain_tool(tmp_path: Path) -> None:
    server = _server(tmp_path)

    async def _seed() -> None:
        database = Database(server.settings.service.database_url)
        await database.init()
        try:
            audit = AuditLog(database.session_factory, enabled=True)
            await audit.append("test_event", {"request_id": "r1", "tenant_id": "default"})
        finally:
            await database.dispose()

    asyncio.run(_seed())
    response = server.handle_message(
        {"jsonrpc": "2.0", "id": 30, "method": "tools/call", "params": {"name": "verify_audit_chain"}}
    )
    assert response is not None
    payload = _parse_result(response)
    assert payload["valid"] is True
    assert payload["event_count"] == 1
    assert len(payload["head_hash"]) == 64
    assert payload["signature_mode"] == "sha256"


def test_mcp_errors_are_clean(tmp_path: Path) -> None:
    server = _server(tmp_path)
    unknown_method = server.handle_message({"jsonrpc": "2.0", "id": 40, "method": "nope"})
    assert unknown_method is not None
    assert unknown_method["error"]["code"] == -32601

    unknown_tool = server.handle_message(
        {"jsonrpc": "2.0", "id": 41, "method": "tools/call", "params": {"name": "nope", "arguments": {}}}
    )
    assert unknown_tool is not None
    assert unknown_tool["error"]["code"] == -32602
    assert "nope" not in unknown_tool["error"]["message"]

    missing_prompt = server.handle_message(
        {"jsonrpc": "2.0", "id": 42, "method": "tools/call", "params": {"name": "classify_eu_ai_act", "arguments": {}}}
    )
    assert missing_prompt is not None
    assert missing_prompt["error"]["code"] == -32602

    bad_purpose = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 43,
            "method": "tools/call",
            "params": {
                "name": "simulate_policy",
                "arguments": {"prompt": "hello secret@example.com", "purpose_id": "does_not_exist"},
            },
        }
    )
    assert bad_purpose is not None
    assert bad_purpose["error"]["code"] == -32602
    assert "secret@example.com" not in json.dumps(bad_purpose)


def test_mcp_stdio_roundtrip(tmp_path: Path) -> None:
    server = _server(tmp_path)
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "classify_eu_ai_act", "arguments": {"prompt": "Create a deepfake video."}},
        },
    ]
    stdin = io.StringIO("\n".join(json.dumps(message) for message in messages) + "\nnot-json\n")
    stdout = io.StringIO()
    serve_stdio(server, stdin=stdin, stdout=stdout)
    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert [line.get("id") for line in lines] == [1, 2, 3, None]
    assert lines[0]["result"]["serverInfo"]["name"]
    assert len(lines[1]["result"]["tools"]) == 3
    payload = _parse_result(lines[2])
    assert payload["synthetic_notice"] is True
    assert lines[3]["error"]["code"] == -32700


def test_mcp_server_accepts_loaded_policy(tmp_path: Path) -> None:
    settings: PolicyConfig = make_settings(tmp_path)
    server = MCPServer(settings)
    assert server.settings is settings
