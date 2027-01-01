from __future__ import annotations

import uuid

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from compliance_harness.api.deps import ClientRole, Container
from compliance_harness.core.models import ChatCompletionRequest, ChatCompletionResponse, ErrorResponse
from compliance_harness.core.transparency import TransparencyService

router = APIRouter(prefix="/api/v1", tags=["gateway"])


@router.post(
    "/chat/completions",
    response_model=ChatCompletionResponse,
    responses={
        202: {"model": ErrorResponse, "description": "Human approval pending (Art. 14)"},
        400: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    summary="OpenAI-compatible chat completion with EU AI Act enforcement (JSON or SSE when stream=true)",
)
async def chat_completions(
    payload: ChatCompletionRequest,
    request: Request,
    principal: ClientRole,
    container: Container,
) -> Response:
    explicit_locale = (payload.metadata.locale if payload.metadata else None) or request.headers.get("x-ai-locale")
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    if payload.stream:
        return await container.router.handle_chat_stream(
            payload,
            request_id=request_id,
            accept_language=request.headers.get("accept-language"),
            header_purpose=request.headers.get("x-ai-purpose"),
            header_locale=explicit_locale,
            tenant_id=principal.tenant_id,
        )

    response = await container.router.handle_chat(
        payload,
        request_id=request_id,
        accept_language=request.headers.get("accept-language"),
        header_purpose=request.headers.get("x-ai-purpose"),
        header_locale=explicit_locale,
        tenant_id=principal.tenant_id,
    )
    headers = TransparencyService.response_headers(
        request_id=request_id,
        risk_level=response.compliance.risk_level,
        disclosure=response.compliance.transparency_notice,
        audit_hash=response.compliance.audit_hash,
    )
    return JSONResponse(content=response.model_dump(mode="json"), headers=headers)
