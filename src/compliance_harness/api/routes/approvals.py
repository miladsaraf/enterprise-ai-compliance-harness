from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query, Request

from compliance_harness.api.deps import AuditorRole, Container, ReviewerRole
from compliance_harness.core.models import (
    ApprovalCounts,
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalListResponse,
    ApprovalRejectRequest,
    ApprovalTicketResponse,
)
from compliance_harness.db.tables import ApprovalTicket

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])


def ticket_to_response(ticket: ApprovalTicket) -> ApprovalTicketResponse:
    return ApprovalTicketResponse(
        id=ticket.id,
        tenant_id=ticket.tenant_id,
        request_id=ticket.request_id,
        source=ticket.source,
        status=ticket.status,  # type: ignore[arg-type]
        action=ticket.action,
        risk_level=ticket.risk_level,
        locale=ticket.locale,
        purpose_id=ticket.purpose_id,
        model=ticket.model,
        agent_role=ticket.agent_role,
        reason=ticket.reason,
        details=ticket.details or {},
        created_at=ticket.created_at,
        expires_at=ticket.expires_at,
        decided_at=ticket.decided_at,
        reviewer_id=ticket.reviewer_id,
        rationale=ticket.rationale,
    )


@router.get("", response_model=ApprovalListResponse, summary="List human-approval tickets in the caller's tenant")
async def list_approvals(
    principal: AuditorRole,
    container: Container,
    status: Literal["pending", "approved", "rejected"] | None = None,
    risk_level: Literal["prohibited", "high_risk", "limited_risk", "minimal_risk"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApprovalListResponse:
    tenant_id = principal.tenant_id
    tickets, total = await container.approvals.list_tickets(
        status=status,
        risk_level=risk_level,
        tenant_id=tenant_id,
        limit=limit,
        offset=offset,
    )
    counts = await container.approvals.counts(tenant_id=tenant_id)
    return ApprovalListResponse(
        tickets=[ticket_to_response(ticket) for ticket in tickets],
        total=total,
        limit=limit,
        offset=offset,
        counts=ApprovalCounts(**counts),
    )


@router.get("/{ticket_id}", response_model=ApprovalTicketResponse, summary="Get one approval ticket")
async def get_approval(
    ticket_id: str,
    request: Request,
    principal: AuditorRole,
    container: Container,
) -> ApprovalTicketResponse:
    locale = container.translator.negotiate(request.headers.get("accept-language"))
    ticket = await container.approvals.get_ticket(ticket_id, tenant_id=principal.tenant_id, locale=locale)
    return ticket_to_response(ticket)


@router.post("/{ticket_id}/approve", response_model=ApprovalDecisionResponse, summary="Approve a pending ticket")
async def approve_ticket(
    ticket_id: str,
    payload: ApprovalDecisionRequest,
    request: Request,
    principal: ReviewerRole,
    container: Container,
) -> ApprovalDecisionResponse:
    locale = container.translator.negotiate(request.headers.get("accept-language"))
    ticket, record = await container.approvals.decide(
        ticket_id,
        approved=True,
        reviewer_id=payload.reviewer_id,
        rationale=payload.rationale,
        locale=locale,
        tenant_id=principal.tenant_id,
    )
    return ApprovalDecisionResponse(
        ticket=ticket_to_response(ticket),
        message=container.translator.translate("approvals.approved", locale=locale, ticket_id=ticket.id),
        audit_seq=record.seq if record else None,
        audit_hash=record.event_hash if record else None,
    )


@router.post("/{ticket_id}/reject", response_model=ApprovalDecisionResponse, summary="Reject a pending ticket")
async def reject_ticket(
    ticket_id: str,
    payload: ApprovalRejectRequest,
    request: Request,
    principal: ReviewerRole,
    container: Container,
) -> ApprovalDecisionResponse:
    locale = container.translator.negotiate(request.headers.get("accept-language"))
    ticket, record = await container.approvals.decide(
        ticket_id,
        approved=False,
        reviewer_id=payload.reviewer_id,
        rationale=payload.rationale,
        locale=locale,
        tenant_id=principal.tenant_id,
    )
    return ApprovalDecisionResponse(
        ticket=ticket_to_response(ticket),
        message=container.translator.translate("approvals.rejected", locale=locale, ticket_id=ticket.id),
        audit_seq=record.seq if record else None,
        audit_hash=record.event_hash if record else None,
    )
