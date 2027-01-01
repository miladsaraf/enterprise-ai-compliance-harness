from __future__ import annotations

from tests.conftest import Harness


async def test_allow_redacts_pii_before_response_and_audit(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={
            "tool": "send_email",
            "arguments": {
                "to": "max.mustermann@example.com",
                "body": "Invoice for IBAN DE89370400440532013000",
                "cc": ["anna.schmidt@example.com"],
                "attempts": 3,
            },
            "agent_role": "support-agent",
            "purpose_id": "customer_support",
            "locale": "en",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["decision"] == "ALLOW"
    assert body["rule_id"] is None
    assert body["locale"] == "en"
    assert body["agent_role"] == "support-agent"
    assert body["message"] == "The tool call is allowed by policy."
    assert body["redaction_count"] >= 3
    dumped = str(body["redacted_arguments"])
    assert "max.mustermann@example.com" not in dumped
    assert "anna.schmidt@example.com" not in dumped
    assert "DE89370400440532013000" not in dumped
    assert body["redacted_arguments"]["attempts"] == 3
    assert body["audit_hash"]

    export = await harness.client.get("/api/v1/reports/audit-export")
    assert export.status_code == 200
    export_text = export.text
    assert "max.mustermann@example.com" not in export_text
    assert "DE89370400440532013000" not in export_text
    event = next(e for e in export.json()["events"] if e["event_type"] == "tool_evaluated")
    assert event["payload"]["tool"] == "send_email"
    assert event["payload"]["redacted_arguments"]["to"].startswith("<EMAIL_")
    assert export.json()["verification"]["valid"] is True


async def test_destructive_tool_is_blocked(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "delete_records", "arguments": {"table": "customers"}, "locale": "de"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "BLOCK"
    assert body["rule_id"] == "tool_destructive_operation"
    assert body["risk_level"] == "high_risk"
    assert body["ticket_id"] is None
    assert "Art. 14" in " ".join(body["legal_references"])
    assert "blockiert" in body["message"]


async def test_shell_tool_creates_pending_ticket(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "shell_exec", "arguments": {"cmd": "ls -la"}, "agent_role": "ops-agent"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "REQUIRE_APPROVAL"
    assert body["ticket_id"]
    assert body["rule_id"] == "tool_shell_execution"
    assert body["message"].startswith("Der Tool-Aufruf erfordert")

    listing = await harness.client.get("/api/v1/approvals", params={"status": "pending"})
    ticket = listing.json()["tickets"][0]
    assert ticket["id"] == body["ticket_id"]
    assert ticket["source"] == "tool"
    assert ticket["action"] == "tool:shell_exec"
    assert ticket["agent_role"] == "ops-agent"
    assert ticket["details"]["arguments"] == {"cmd": "ls -la"}
    assert ticket["expires_at"] is None


async def test_risk_tier_override_prohibited_blocks(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={
            "tool": "read_document",
            "arguments": {"id": "doc-1"},
            "risk_tier": "prohibited",
            "locale": "en",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "BLOCK"
    assert body["risk_level"] == "prohibited"
    assert body["policy_reason"].startswith("Prohibited practice")


async def test_high_risk_purpose_escalates_tool_to_approval(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={
            "tool": "read_document",
            "arguments": {"id": "cv-42"},
            "purpose_id": "recruitment_screening",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["risk_level"] == "high_risk"
    assert body["decision"] == "REQUIRE_APPROVAL"
    assert body["ticket_id"]
    assert any("Annex III(4)" in ref for ref in body["legal_references"])


async def test_unknown_purpose_and_unknown_fields_are_rejected(harness: Harness) -> None:
    unknown_purpose = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "read_document", "purpose_id": "nope", "locale": "en"},
    )
    assert unknown_purpose.status_code == 400
    assert unknown_purpose.json()["error"]["code"] == "purpose_unknown"

    extra_field = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "read_document", "raw_sql": "SELECT 1"},
    )
    assert extra_field.status_code == 400
