from __future__ import annotations

from fastapi import APIRouter

from compliance_harness.api.deps import Container, PrincipalDep
from compliance_harness.core.models import AuthMeResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/me", response_model=AuthMeResponse, summary="Caller identity: tenant, role and auth mode")
async def me(principal: PrincipalDep, container: Container) -> AuthMeResponse:
    return AuthMeResponse(
        tenant_id=principal.tenant_id,
        role=principal.role,
        key_id=principal.key_id,
        name=principal.name,
        auth_mode=container.settings.auth.mode,
    )
