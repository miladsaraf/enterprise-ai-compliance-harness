from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from compliance_harness.core.exceptions import (
    AdapterError,
    ApprovalConflictError,
    ApprovalNotFoundError,
)
from compliance_harness.db.tables import ApprovalTicket
from compliance_harness.services.adapters.hitl import HumanApprovalAdapter
from compliance_harness.services.webhooks import WebhookDispatcher
from compliance_harness.telemetry.audit import AuditLog, AuditRecord
from compliance_harness.telemetry.metrics import HarnessMetrics

_logger = structlog.get_logger("compliance_harness.approvals")


class ApprovalService:
    """Persistent, tenant-scoped approval queue backed by SQLAlchemy and bridged to the agent-approval file gate."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        hitl: HumanApprovalAdapter,
        audit: AuditLog,
        *,
        timeout_seconds: float = 300.0,
        metrics: HarnessMetrics | None = None,
        webhooks: WebhookDispatcher | None = None,
    ) -> None:
        self._sessions = session_factory
        self._hitl = hitl
        self._audit = audit
        self._timeout_seconds = timeout_seconds
        self._metrics = metrics
        self._webhooks = webhooks

    async def open_ticket(
        self,
        *,
        ticket_id: str,
        request_id: str | None,
        source: str,
        action: str,
        risk_level: str,
        locale: str | None,
        purpose_id: str | None = None,
        model: str | None = None,
        agent_role: str | None = None,
        reason: str = "",
        details: dict[str, Any] | None = None,
        waiting: bool = False,
        tenant_id: str = "default",
    ) -> ApprovalTicket:
        now = datetime.now(UTC)
        ticket = ApprovalTicket(
            id=ticket_id,
            tenant_id=tenant_id,
            request_id=request_id,
            source=source,
            status="pending",
            action=action,
            risk_level=risk_level,
            locale=locale,
            purpose_id=purpose_id,
            model=model,
            agent_role=agent_role,
            reason=reason,
            details=details or {},
            created_at=now,
            expires_at=now + timedelta(seconds=self._timeout_seconds) if waiting else None,
        )
        async with self._sessions() as session:
            session.add(ticket)
            await session.commit()
        if self._webhooks is not None:
            self._webhooks.emit(
                "hitl.pending",
                {
                    "ticket_id": ticket.id,
                    "tenant_id": tenant_id,
                    "source": source,
                    "action": action,
                    "risk_level": risk_level,
                    "purpose_id": purpose_id,
                    "request_id": request_id,
                },
            )
        return ticket

    async def get_ticket(
        self,
        ticket_id: str,
        *,
        tenant_id: str | None = None,
        locale: str | None = None,
    ) -> ApprovalTicket:
        async with self._sessions() as session:
            ticket = await session.get(ApprovalTicket, ticket_id)
        if ticket is None or (tenant_id is not None and ticket.tenant_id != tenant_id):
            # Cross-tenant lookups return 404 so the existence of another tenant's ticket is not disclosed.
            raise ApprovalNotFoundError(ticket_id, locale=locale)
        return ticket

    async def list_tickets(
        self,
        *,
        status: str | None,
        risk_level: str | None = None,
        tenant_id: str | None = None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalTicket], int]:
        async with self._sessions() as session:
            query = select(ApprovalTicket)
            count_query = select(func.count()).select_from(ApprovalTicket)
            filters = []
            if status:
                filters.append(ApprovalTicket.status == status)
            if risk_level:
                filters.append(ApprovalTicket.risk_level == risk_level)
            if tenant_id is not None:
                filters.append(ApprovalTicket.tenant_id == tenant_id)
            for condition in filters:
                query = query.where(condition)
                count_query = count_query.where(condition)
            total = int((await session.execute(count_query)).scalar_one())
            rows = (
                await session.execute(
                    query.order_by(ApprovalTicket.created_at.desc(), ApprovalTicket.id.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).scalars().all()
        return list(rows), total

    async def counts(self, *, tenant_id: str | None = None) -> dict[str, int]:
        counts = {"pending": 0, "approved": 0, "rejected": 0}
        async with self._sessions() as session:
            query = select(ApprovalTicket.status, func.count()).group_by(ApprovalTicket.status)
            if tenant_id is not None:
                query = query.where(ApprovalTicket.tenant_id == tenant_id)
            rows = (await session.execute(query)).all()
        for status, count in rows:
            if status in counts:
                counts[str(status)] = int(count)
        return counts

    async def record_outcome(
        self,
        ticket_id: str,
        *,
        approved: bool,
        approver: str | None,
        comment: str | None,
    ) -> None:
        """Record the decision observed by the waiting gateway request (no-op if the API already decided)."""
        values = {
            "status": "approved" if approved else "rejected",
            "decided_at": datetime.now(UTC),
            "reviewer_id": approver,
            "rationale": comment,
        }
        async with self._sessions() as session:
            await session.execute(
                update(ApprovalTicket)
                .where(ApprovalTicket.id == ticket_id, ApprovalTicket.status == "pending")
                .values(**values)
            )
            await session.commit()

    async def close_unavailable(self, ticket_id: str, detail: str) -> None:
        """Reject a ticket that can never be approved because the approval gate is unavailable."""
        async with self._sessions() as session:
            await session.execute(
                update(ApprovalTicket)
                .where(ApprovalTicket.id == ticket_id, ApprovalTicket.status == "pending")
                .values(
                    status="rejected",
                    decided_at=datetime.now(UTC),
                    reviewer_id="system",
                    rationale=f"approval gate unavailable: {detail}",
                )
            )
            await session.commit()

    async def decide(
        self,
        ticket_id: str,
        *,
        approved: bool,
        reviewer_id: str,
        rationale: str | None,
        locale: str | None = None,
        tenant_id: str | None = None,
    ) -> tuple[ApprovalTicket, AuditRecord | None]:
        ticket = await self.get_ticket(ticket_id, tenant_id=tenant_id, locale=locale)
        if ticket.status != "pending":
            raise ApprovalConflictError(ticket_id, ticket.status, locale=locale)

        new_status = "approved" if approved else "rejected"
        now = datetime.now(UTC)
        # SQLite returns naive datetimes; normalise before comparing against an aware clock.
        expires_at = ticket.expires_at
        if expires_at is not None and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        waiting = expires_at is not None and now < expires_at and self._hitl.enabled
        if waiting:
            try:
                await asyncio.to_thread(
                    self._hitl.write_decision, ticket.id, approved, reviewer_id, rationale or ""
                )
            except AdapterError as exc:
                exc.locale = exc.locale or locale
                if self._hitl.fail_mode == "closed":
                    raise
                _logger.warning("approval_decision_file_failed", ticket_id=ticket.id, code=exc.code)

        async with self._sessions() as session:
            result = await session.execute(
                update(ApprovalTicket)
                .where(ApprovalTicket.id == ticket_id, ApprovalTicket.status == "pending")
                .values(status=new_status, decided_at=now, reviewer_id=reviewer_id, rationale=rationale)
            )
            await session.commit()
        current = await self.get_ticket(ticket_id, tenant_id=tenant_id, locale=locale)
        rowcount = int(getattr(result, "rowcount", 0) or 0)
        # The waiting gateway request may have recorded the same decision from the file gate first.
        if rowcount == 0 and (
            current.status != new_status or (current.reviewer_id or reviewer_id) != reviewer_id
        ):
            raise ApprovalConflictError(ticket_id, current.status, locale=locale)
        record = await self._audit.append(
            "APPROVED" if approved else "REJECTED",
            {
                "ticket_id": current.id,
                "request_id": current.request_id,
                "source": current.source,
                "action": current.action,
                "risk_level": current.risk_level,
                "reviewer_id": reviewer_id,
                "rationale": rationale,
                "decision": new_status,
                "tenant_id": current.tenant_id,
            },
            request_id=current.request_id,
            locale=current.locale,
            risk_level=current.risk_level,
            tenant_id=current.tenant_id,
        )
        if self._metrics is not None:
            self._metrics.hitl_decisions.labels(decision=new_status).inc()
            created = current.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=UTC)
            self._metrics.hitl_decision_latency.observe(max(0.0, (now - created).total_seconds()))
        return current, record
