from __future__ import annotations

from fastapi import APIRouter, Request

from compliance_harness.api.deps import AllRoles, Container
from compliance_harness.core.models import PurposeRegisterResponse
from compliance_harness.services.register import build_purpose_register

router = APIRouter(prefix="/api/v1/register", tags=["register"])


@router.get(
    "/purposes",
    response_model=PurposeRegisterResponse,
    summary="Purpose register for Art. 49 / Art. 6(3) documentation",
)
async def purposes(
    request: Request,
    principal: AllRoles,
    container: Container,
    locale: str | None = None,
) -> PurposeRegisterResponse:
    negotiated = container.translator.negotiate(request.headers.get("accept-language"), locale)
    settings = container.policies.policy_for(principal.tenant_id)
    return build_purpose_register(settings, container.translator, negotiated)
