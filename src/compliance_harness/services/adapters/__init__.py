from __future__ import annotations

from dataclasses import dataclass

from compliance_harness.config import PolicyConfig
from compliance_harness.services.adapters.edge import EdgeRuntimeAdapter
from compliance_harness.services.adapters.hitl import HumanApprovalAdapter
from compliance_harness.services.adapters.pii import PIIShieldAdapter
from compliance_harness.services.adapters.pqc import PQCCBOMAdapter
from compliance_harness.services.adapters.protocols import (
    AdapterStatus,
    ApprovalOutcome,
    GroundingResult,
    OptionalAdapter,
    RedactionResult,
)
from compliance_harness.services.adapters.rag import RAGGroundingAdapter

__all__ = [
    "AdapterRegistry",
    "AdapterStatus",
    "ApprovalOutcome",
    "EdgeRuntimeAdapter",
    "GroundingResult",
    "HumanApprovalAdapter",
    "OptionalAdapter",
    "PIIShieldAdapter",
    "PQCCBOMAdapter",
    "RAGGroundingAdapter",
    "RedactionResult",
    "build_adapters",
]


@dataclass(slots=True)
class AdapterRegistry:
    pii: PIIShieldAdapter
    rag: RAGGroundingAdapter
    hitl: HumanApprovalAdapter
    pqc: PQCCBOMAdapter
    edge: EdgeRuntimeAdapter

    def all(self) -> tuple[OptionalAdapter, ...]:
        return (self.pii, self.rag, self.hitl, self.pqc, self.edge)

    def statuses(self) -> list[AdapterStatus]:
        return [adapter.status() for adapter in self.all()]

    def by_name(self, name: str) -> OptionalAdapter | None:
        return next((adapter for adapter in self.all() if adapter.name == name), None)


def build_adapters(policy: PolicyConfig) -> AdapterRegistry:
    config = policy.adapters
    return AdapterRegistry(
        pii=PIIShieldAdapter(
            enabled=config.pii.enabled,
            fail_mode=config.pii.fail_mode,
            region=config.pii.region,
        ),
        rag=RAGGroundingAdapter(
            enabled=config.rag.enabled,
            fail_mode=config.rag.fail_mode,
            min_score=config.rag.min_score,
            require_citations=config.rag.require_citations,
        ),
        hitl=HumanApprovalAdapter(
            enabled=config.hitl.enabled,
            fail_mode=config.hitl.fail_mode,
            directory=config.hitl.directory,
            audit_path=config.hitl.audit_path,
            timeout_seconds=config.hitl.timeout_seconds,
            poll_seconds=config.hitl.poll_seconds,
            signing_key=config.hitl.signing_key,
        ),
        pqc=PQCCBOMAdapter(
            enabled=config.pqc.enabled,
            fail_mode=config.pqc.fail_mode,
            scan_root=config.pqc.scan_root,
            ignore_dirs=config.pqc.ignore_dirs,
        ),
        edge=EdgeRuntimeAdapter(
            enabled=config.edge.enabled,
            fail_mode=config.edge.fail_mode,
            mode=config.edge.mode,
        ),
    )
