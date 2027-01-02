from __future__ import annotations

from fastapi import APIRouter

from compliance_harness.api.deps import AuditorRole, Container
from compliance_harness.core.models import AuditCheckpointResponse, AuditVerifyResponse

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get(
    "/verify",
    response_model=AuditVerifyResponse,
    summary="Verify the SHA-256 hash chain of the audit log",
)
async def verify_audit(principal: AuditorRole, container: Container) -> AuditVerifyResponse:
    verification = await container.audit.verify()
    return AuditVerifyResponse(
        valid=verification.valid,
        event_count=verification.event_count,
        head_hash=verification.head_hash,
        signature_mode=verification.signature_mode,
        broken_at_seq=verification.broken_at_seq,
        detail=verification.detail,
    )


@router.get(
    "/checkpoint",
    response_model=AuditCheckpointResponse,
    summary="Export a signed audit checkpoint that anchors the chain head outside the database",
)
async def audit_checkpoint(principal: AuditorRole, container: Container) -> AuditCheckpointResponse:
    checkpoint = await container.audit.checkpoint(policy_sha256=container.settings.policy_hash)
    return AuditCheckpointResponse(**checkpoint)
