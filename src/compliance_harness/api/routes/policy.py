from __future__ import annotations

import uuid

from fastapi import APIRouter, Request

from compliance_harness.api.deps import AllRoles, Container
from compliance_harness.core.models import ErrorResponse, PolicySimulateRequest, PolicySimulateResponse

router = APIRouter(prefix="/api/v1/policy", tags=["policy"])


@router.post(
    "/simulate",
    response_model=PolicySimulateResponse,
    responses={400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    summary="Dry-run the active policy: classification, PII preview and Art. 14/50 decisions without an upstream call",
)
async def simulate_policy(
    payload: PolicySimulateRequest,
    request: Request,
    principal: AllRoles,
    container: Container,
) -> PolicySimulateResponse:
    explicit_locale = payload.locale or request.headers.get("x-ai-locale")
    locale = container.translator.negotiate(request.headers.get("accept-language"), explicit_locale)
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    return await container.simulator.simulate(
        payload,
        principal=principal,
        request_id=request_id,
        locale=locale,
    )
