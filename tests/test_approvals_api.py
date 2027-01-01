from __future__ import annotations

import asyncio
from pathlib import Path

from tests.conftest import Harness


async def _create_pending_chat_ticket(harness: Harness, content: str = "Rank candidates for hiring: Alice, Bob.") -> str:
    response = await harness.chat(content, metadata={"purpose_id": "recruitment_screening"})
    assert response.status_code == 202, response.text
    return response.json()["error"]["compliance"]["approval_id"]


async def test_approval_queue_lists_pending_and_filters(harness: Harness) -> None:
    ticket_id = await _create_pending_chat_ticket(harness)

    listing = await harness.client.get("/api/v1/approvals", params={"status": "pending"})
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 1
    assert body["counts"]["pending"] == 1
    ticket = body["tickets"][0]
    assert ticket["id"] == ticket_id
    assert ticket["status"] == "pending"
    assert ticket["source"] == "chat"
    assert ticket["risk_level"] == "high_risk"
    assert ticket["purpose_id"] == "recruitment_screening"
    assert ticket["expires_at"] is not None

    empty = await harness.client.get("/api/v1/approvals", params={"status": "approved"})
    assert empty.json()["total"] == 0

    detail = await harness.client.get(f"/api/v1/approvals/{ticket_id}")
    assert detail.status_code == 200
    assert detail.json()["action"] == "chat.completion"


async def test_unknown_ticket_returns_localized_404(harness: Harness) -> None:
    response = await harness.client.get(
        "/api/v1/approvals/does-not-exist", headers={"accept-language": "en"}
    )
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "approval_not_found"
    assert "does-not-exist" in body["error"]["message"]

    german = await harness.client.get("/api/v1/approvals/does-not-exist")
    assert german.json()["error"]["compliance"]["locale"] == "de"


async def test_approve_ticket_appends_audit_and_blocks_double_decision(harness: Harness) -> None:
    ticket_id = await _create_pending_chat_ticket(harness)

    approved = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve",
        json={"reviewer_id": "dpo@example.com", "rationale": "Reviewed under Art. 14"},
        headers={"accept-language": "en"},
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["ticket"]["status"] == "approved"
    assert body["ticket"]["reviewer_id"] == "dpo@example.com"
    assert body["ticket"]["rationale"] == "Reviewed under Art. 14"
    assert body["ticket"]["decided_at"] is not None
    assert body["message"] == f"Approval {ticket_id} was granted."
    assert body["audit_hash"]
    assert body["audit_seq"] == 2  # 1 = approval_pending, 2 = APPROVED

    conflict = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve", json={"reviewer_id": "other@example.com"}
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "approval_conflict"

    reject_conflict = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/reject",
        json={"reviewer_id": "other@example.com", "rationale": "too late"},
    )
    assert reject_conflict.status_code == 409

    export = await harness.client.get("/api/v1/reports/audit-export")
    event_types = [event["event_type"] for event in export.json()["events"]]
    assert "APPROVED" in event_types
    assert export.json()["verification"]["valid"] is True
    approved_event = next(event for event in export.json()["events"] if event["event_type"] == "APPROVED")
    assert approved_event["payload"]["reviewer_id"] == "dpo@example.com"


async def test_reject_requires_rationale_and_records_event(harness: Harness) -> None:
    response = await harness.client.post(
        "/api/v1/tools/evaluate",
        json={"tool": "shell_exec", "arguments": {"cmd": "ls"}, "agent_role": "ops-agent"},
    )
    assert response.status_code == 200
    ticket_id = response.json()["ticket_id"]
    assert ticket_id

    missing_rationale = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/reject", json={"reviewer_id": "ops-lead"}
    )
    assert missing_rationale.status_code == 400

    rejected = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/reject",
        json={"reviewer_id": "ops-lead", "rationale": "Not needed for this task"},
        headers={"accept-language": "fr"},
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["ticket"]["status"] == "rejected"
    assert body["message"] == f"Validation {ticket_id} refusée."

    export = await harness.client.get("/api/v1/reports/audit-export")
    rejected_event = next(e for e in export.json()["events"] if e["event_type"] == "REJECTED")
    assert rejected_event["payload"]["reviewer_id"] == "ops-lead"
    assert rejected_event["payload"]["source"] == "tool"


async def test_approving_waiting_request_releases_gateway(approval_harness: Harness) -> None:
    payload = {
        "messages": [{"role": "user", "content": "Rank these candidates for our hiring decision: Alice, Bob."}],
        "metadata": {"purpose_id": "recruitment_screening"},
    }
    task = asyncio.create_task(approval_harness.client.post("/api/v1/chat/completions", json=payload))

    ticket_id = None
    for _ in range(200):
        listing = await approval_harness.client.get("/api/v1/approvals", params={"status": "pending"})
        tickets = listing.json()["tickets"]
        if tickets:
            ticket_id = tickets[0]["id"]
            break
        await asyncio.sleep(0.02)
    assert ticket_id is not None, "pending ticket never appeared"

    approval = await approval_harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve",
        json={"reviewer_id": "dpo@example.com", "rationale": "Approved through the API"},
    )
    assert approval.status_code == 200, approval.text

    response = await task
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["compliance"]["approval"]["status"] == "approved"
    assert body["compliance"]["approval"]["approver"] == "dpo@example.com"

    detail = await approval_harness.client.get(f"/api/v1/approvals/{ticket_id}")
    assert detail.json()["status"] == "approved"
    assert detail.json()["reviewer_id"] == "dpo@example.com"

    export = await approval_harness.client.get("/api/v1/reports/audit-export")
    assert any(event["event_type"] == "APPROVED" for event in export.json()["events"])
    assert export.json()["verification"]["valid"] is True


async def test_approving_expired_ticket_does_not_write_decision_file(harness: Harness) -> None:
    ticket_id = await _create_pending_chat_ticket(harness)
    decision_file = Path(harness.settings.adapters.hitl.directory) / "decided" / f"{ticket_id}.json"
    response = await harness.client.post(
        f"/api/v1/approvals/{ticket_id}/approve", json={"reviewer_id": "dpo@example.com"}
    )
    assert response.status_code == 200
    assert not decision_file.exists()
