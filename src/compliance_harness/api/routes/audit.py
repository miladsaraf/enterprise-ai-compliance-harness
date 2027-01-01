from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from compliance_harness.api.deps import get_container
from compliance_harness.core.models import AuditVerifyResponse

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get(
    "/verify",
    response_model=AuditVerifyResponse,
    summary="Verify the SHA-256 hash chain of the audit log",
)
async def verify_audit(container: Any = Depends(get_container)) -> AuditVerifyResponse:
    verification = await container.audit.verify()
    return AuditVerifyResponse(
        valid=verification.valid,
        event_count=verification.event_count,
        head_hash=verification.head_hash,
        signature_mode=verification.signature_mode,
        broken_at_seq=verification.broken_at_seq,
        detail=verification.detail,
    )
