from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import Response

from compliance_harness.api.deps import AuditorRole, Container
from compliance_harness.telemetry.metrics import CONTENT_TYPE

router = APIRouter(tags=["metrics"])


@router.get(
    "/metrics",
    summary="Prometheus metrics in text exposition format",
    include_in_schema=True,
)
async def metrics(principal: AuditorRole, container: Container) -> Response:
    counts = await container.approvals.counts()
    container.metrics.hitl_pending_tickets.set(float(counts.get("pending", 0)))
    return Response(content=container.metrics.render(), media_type=CONTENT_TYPE)
