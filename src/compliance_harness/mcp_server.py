from __future__ import annotations

import asyncio
import json
import sys
import uuid
from typing import Any, TextIO

from compliance_harness import __version__
from compliance_harness.config import PolicyConfig
from compliance_harness.core.exceptions import ComplianceError
from compliance_harness.core.models import PolicySimulateRequest
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.db.database import Database
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import build_adapters
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.services.policy_bundle import TenantPolicyRegistry
from compliance_harness.services.policy_simulator import PolicySimulator
from compliance_harness.services.security import Principal
from compliance_harness.telemetry.audit import AuditLog

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "enterprise-ai-compliance-harness"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "classify_eu_ai_act",
        "description": (
            "Classify a prompt against the configured EU AI Act rules: Art. 5 prohibited practices, "
            "Annex III high-risk use cases and Art. 50 transparency triggers."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Prompt or use-case description to classify."},
                "locale": {"type": "string", "description": "Locale for disclosure text: de, en or fr."},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    },
    {
        "name": "simulate_policy",
        "description": (
            "Dry-run the compliance policy: deterministic risk tier, Art. 14/50 decisions, "
            "redacted PII preview and tool decision. Never calls a model and writes no audit state."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Prompt to simulate."},
                "purpose_id": {"type": "string", "description": "Optional registered purpose id."},
                "locale": {"type": "string", "description": "Locale: de, en or fr."},
                "tool": {"type": "string", "description": "Optional tool name to evaluate."},
                "arguments": {"type": "object", "description": "Optional tool arguments (redacted in preview)."},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    },
    {
        "name": "verify_audit_chain",
        "description": "Verify the SHA-256 hash chain (and optional HMAC signatures) of the audit database.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

_LEGAL_NOTE = "Deterministic engineering rule evaluation; not legal advice or a conformity assessment."


class MCPToolError(Exception):
    """Raised for tool argument or execution errors. Messages never include user prompt or PII."""


def _text_result(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
        "isError": False,
    }


class MCPServer:
    """Stdlib JSON-RPC 2.0 MCP server exposing read/simulate compliance tools."""

    def __init__(self, settings: PolicyConfig) -> None:
        self._settings = settings
        self._translator = Translator(
            default_locale=settings.default_locale,
            supported_locales=settings.supported_locales,
        )
        self._policies = TenantPolicyRegistry(settings)
        self._adapters = build_adapters(settings)
        self._pii = PIIShieldService(self._adapters.pii)
        self._transparency = TransparencyService(settings.transparency, default_locale=settings.default_locale)
        self._simulate_database = Database(settings.service.database_url)
        self._simulate_audit = AuditLog(
            self._simulate_database.session_factory,
            signing_key=settings.audit.signing_key,
            enabled=False,
        )
        self._simulator = PolicySimulator(
            policies=self._policies,
            adapters=self._adapters,
            pii=self._pii,
            transparency=self._transparency,
            audit=self._simulate_audit,
            translator=self._translator,
        )

    @property
    def settings(self) -> PolicyConfig:
        return self._settings

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        """Process one JSON-RPC message. Returns None for notifications."""
        if not isinstance(message, dict):
            return _error(None, -32600, "Invalid Request")
        method = message.get("method")
        msg_id = message.get("id")
        is_notification = "id" not in message
        if method == "initialize":
            result: dict[str, Any] = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": __version__},
                "instructions": (
                    "Read-only and dry-run EU AI Act and GDPR compliance tools. "
                    "No prompts, model calls or audit state changes."
                ),
            }
            return _result(msg_id, result)
        if method == "notifications/initialized":
            return None
        if method == "ping":
            return _result(msg_id, {})
        if method == "tools/list":
            return _result(msg_id, {"tools": TOOLS})
        if method == "tools/call":
            if is_notification:
                return None
            params = message.get("params")
            if not isinstance(params, dict):
                return _error(msg_id, -32602, "Invalid params")
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if not isinstance(name, str) or not isinstance(arguments, dict):
                return _error(msg_id, -32602, "Invalid params")
            try:
                payload = self.call_tool(name, arguments)
            except MCPToolError as exc:
                return _error(msg_id, -32602, str(exc))
            return _result(msg_id, _text_result(payload))
        if is_notification:
            return None
        return _error(msg_id, -32601, "Method not found")

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "classify_eu_ai_act":
            return self._classify(arguments)
        if name == "simulate_policy":
            return self._simulate(arguments)
        if name == "verify_audit_chain":
            return self._verify_audit()
        raise MCPToolError("Unknown tool")

    def _require_prompt(self, arguments: dict[str, Any]) -> str:
        prompt = arguments.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise MCPToolError("'prompt' must be a non-empty string")
        if len(prompt) > 20000:
            raise MCPToolError("'prompt' exceeds the maximum length of 20000 characters")
        return prompt

    def _classify(self, arguments: dict[str, Any]) -> dict[str, Any]:
        prompt = self._require_prompt(arguments)
        locale = self._translator.negotiate(None, arguments.get("locale") if isinstance(arguments.get("locale"), str) else None)
        policy = self._policies.policy_for(None)
        classifier = self._policies.classifier_for(None)
        result = classifier.classify(prompt)
        synthetic = any(match.category == "art50_synthetic_content" for match in result.matches)
        notice = self._transparency.disclosure(locale, synthetic=synthetic)
        hitl = policy.adapters.hitl
        approval_required = bool(
            result.risk_level != "prohibited"
            and hitl.enabled
            and result.risk_level in hitl.approval_required_risks
        )
        return {
            "risk_level": result.risk_level,
            "category": result.category,
            "rule_ids": result.rule_ids,
            "legal_references": result.legal_references,
            "default_applied": result.default_applied,
            "blocked": result.risk_level == "prohibited",
            "approval_required": approval_required,
            "synthetic_notice": synthetic,
            "transparency_notice": notice,
            "policy_version": policy.policy_version,
            "policy_hash": policy.policy_hash,
            "legal_note": _LEGAL_NOTE,
        }

    def _simulate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        prompt = self._require_prompt(arguments)
        purpose_id = arguments.get("purpose_id")
        tool = arguments.get("tool")
        tool_arguments = arguments.get("arguments") or {}
        if tool is not None and not isinstance(tool, str):
            raise MCPToolError("'tool' must be a string")
        if not isinstance(tool_arguments, dict):
            raise MCPToolError("'arguments' must be an object")
        locale = self._translator.negotiate(None, arguments.get("locale") if isinstance(arguments.get("locale"), str) else None)
        try:
            payload = PolicySimulateRequest(
                prompt=prompt,
                purpose_id=purpose_id if isinstance(purpose_id, str) else None,
                locale=locale,
                tool=tool,
                arguments=tool_arguments,
                record_audit=False,
            )
        except ValueError as exc:
            raise MCPToolError(f"invalid arguments: {type(exc).__name__}") from exc
        principal = Principal(tenant_id="default", role="admin")
        try:
            response = asyncio.run(
                self._simulator.simulate(
                    payload,
                    principal=principal,
                    request_id=uuid.uuid4().hex,
                    locale=locale,
                )
            )
        except ComplianceError as exc:
            raise MCPToolError(f"simulation failed: {exc.code}") from exc
        result = response.model_dump(mode="json")
        result["model_called"] = False
        result["audit_state_changed"] = False
        result["legal_note"] = _LEGAL_NOTE
        return result

    def _verify_audit(self) -> dict[str, Any]:
        async def _run() -> dict[str, Any]:
            database = Database(self._settings.service.database_url)
            await database.init()
            try:
                audit = AuditLog(
                    database.session_factory,
                    signing_key=self._settings.audit.signing_key,
                    enabled=True,
                )
                verification = await audit.verify()
            finally:
                await database.dispose()
            return {
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
                "signature_mode": verification.signature_mode,
                "broken_at_seq": verification.broken_at_seq,
                "detail": verification.detail,
            }

        try:
            return asyncio.run(_run())
        except Exception as exc:
            raise MCPToolError(f"audit verification failed: {type(exc).__name__}") from exc


def _result(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def serve_stdio(server: MCPServer, *, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Serve line-delimited JSON-RPC 2.0 on stdio. Protocol messages are the only stdout output."""
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    for raw_line in source:
        line = raw_line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            response: dict[str, Any] | None = _error(None, -32700, "Parse error")
        else:
            response = server.handle_message(message)
        if response is not None:
            sink.write(json.dumps(response, ensure_ascii=False) + "\n")
            sink.flush()

