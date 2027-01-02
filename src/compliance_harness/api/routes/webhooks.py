from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query

from compliance_harness.api.deps import AdminAuditorRole, Container
from compliance_harness.core.models import WebhookDeliveryListResponse, WebhookDeliveryResponse
from compliance_harness.db.tables import WebhookDelivery
from compliance_harness.services.webhooks import list_webhook_deliveries

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


def _delivery_to_response(row: WebhookDelivery) -> WebhookDeliveryResponse:
    return WebhookDeliveryResponse(
        id=row.id,
        tenant_id=row.tenant_id,
        event=row.event,
        url=row.url,
        payload=row.payload or {},
        status=row.status,  # type: ignore[arg-type]
        attempts=row.attempts,
        last_status_code=row.last_status_code,
        last_error=row.last_error,
        created_at=row.created_at,
        last_attempt_at=row.last_attempt_at,
    )


@router.get(
    "/deliveries",
    response_model=WebhookDeliveryListResponse,
    summary="List webhook delivery attempts in the caller's tenant (metadata only)",
)
async def list_deliveries(
    principal: AdminAuditorRole,
    container: Container,
    status: Literal["pending", "delivered", "dead_letter"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> WebhookDeliveryListResponse:
    rows, total = await list_webhook_deliveries(
        container.database.session_factory,
        tenant_id=principal.tenant_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return WebhookDeliveryListResponse(
        deliveries=[_delivery_to_response(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
