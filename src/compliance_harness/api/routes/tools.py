from __future__ import annotations

import uuid

from fastapi import APIRouter, Request

from compliance_harness.api.deps import ClientRole, Container
from compliance_harness.core.models import ToolEvaluateRequest, ToolEvaluateResponse

router = APIRouter(prefix="/api/v1/tools", tags=["tools"])


@router.post(
    "/evaluate",
    response_model=ToolEvaluateResponse,
    summary="Evaluate an MCP / tool call against governance policy (ALLOW | BLOCK | REQUIRE_APPROVAL)",
)
async def evaluate_tool(
    payload: ToolEvaluateRequest,
    request: Request,
    principal: ClientRole,
    container: Container,
) -> ToolEvaluateResponse:
    explicit_locale = payload.locale or request.headers.get("x-ai-locale")
    locale = container.translator.negotiate(request.headers.get("accept-language"), explicit_locale)
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    return await container.tools.evaluate(
        payload,
        request_id=request_id,
        locale=locale,
        tenant_id=principal.tenant_id,
    )
