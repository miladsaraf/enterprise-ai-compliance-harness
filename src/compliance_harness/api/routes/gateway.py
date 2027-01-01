from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from compliance_harness.api.deps import get_container
from compliance_harness.core.exceptions import InvalidRequestError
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
    summary="OpenAI-compatible chat completion with EU AI Act enforcement",
)
async def chat_completions(
    payload: ChatCompletionRequest,
    request: Request,
    container: Any = Depends(get_container),
) -> JSONResponse:
    explicit_locale = (payload.metadata.locale if payload.metadata else None) or request.headers.get("x-ai-locale")
    locale = container.translator.negotiate(request.headers.get("accept-language"), explicit_locale)
    if payload.stream:
        raise InvalidRequestError(
            message_key="errors.stream_not_supported",
            details={"param": "stream"},
            locale=locale,
        )

    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    response = await container.router.handle_chat(
        payload,
        request_id=request_id,
        accept_language=request.headers.get("accept-language"),
        header_purpose=request.headers.get("x-ai-purpose"),
        header_locale=explicit_locale,
    )
    headers = TransparencyService.response_headers(
        request_id=request_id,
        risk_level=response.compliance.risk_level,
        disclosure=response.compliance.transparency_notice,
        audit_hash=response.compliance.audit_hash,
    )
    return JSONResponse(content=response.model_dump(mode="json"), headers=headers)
