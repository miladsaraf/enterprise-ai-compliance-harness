from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from compliance_harness import __version__
from compliance_harness.api.deps import get_container
from compliance_harness.core.models import AdapterStatusModel, HealthResponse

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health, policy hash and live adapter matrix",
)
async def health(container: Any = Depends(get_container)) -> HealthResponse:
    statuses = [AdapterStatusModel(**status.to_dict()) for status in container.adapters.statuses()]
    return HealthResponse(
        status="ok",
        service="enterprise-ai-compliance-harness",
        version=__version__,
        policy_hash=container.settings.policy_hash,
        default_locale=container.settings.default_locale,
        supported_locales=list(container.settings.supported_locales),
        audit_mode=container.audit.signature_mode,
        adapters=statuses,
    )
