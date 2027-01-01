from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from typing import Any

import structlog

from compliance_harness.config import PolicyConfig, RiskLevel, ToolDecision
from compliance_harness.core.classifier import RiskClassifier, escalate_risk
from compliance_harness.core.exceptions import AdapterError, AuditIntegrityError, PurposeError
from compliance_harness.core.models import ToolEvaluateRequest, ToolEvaluateResponse
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.services.policy_bundle import TenantPolicyRegistry
from compliance_harness.telemetry.audit import AuditLog
from compliance_harness.telemetry.metrics import HarnessMetrics

_logger = structlog.get_logger("compliance_harness.tools")

_DECISION_MESSAGE_KEYS: dict[ToolDecision, str] = {
    "ALLOW": "tools.decision_allow",
    "BLOCK": "tools.decision_block",
    "REQUIRE_APPROVAL": "tools.decision_require_approval",
}


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


class ToolGovernanceService:
    """MCP / tool-call governance: redact arguments, apply policy, open approval tickets, audit."""

    def __init__(
        self,
        *,
        policy: PolicyConfig,
        classifier: RiskClassifier,
        adapters: AdapterRegistry,
        pii: PIIShieldService,
        approvals: ApprovalService,
        audit: AuditLog,
        translator: Translator,
        policies: TenantPolicyRegistry | None = None,
        metrics: HarnessMetrics | None = None,
    ) -> None:
        self._policy = policy
        self._classifier = classifier
        self._adapters = adapters
        self._pii = pii
        self._approvals = approvals
        self._audit = audit
        self._translator = translator
        self._policies = policies or TenantPolicyRegistry(policy)
        self._metrics = metrics

    async def evaluate(
        self,
        request: ToolEvaluateRequest,
        *,
        request_id: str,
        locale: str,
        tenant_id: str = "default",
    ) -> ToolEvaluateResponse:
        warnings: list[str] = []
        policy = self._policies.policy_for(tenant_id)
        classifier = self._policies.classifier_for(tenant_id)
        rules = tuple((rule, re.compile(rule.tool_pattern, re.IGNORECASE)) for rule in policy.tools.rules)
        arguments = copy.deepcopy(request.arguments)
        redacted_arguments, redaction_count, redaction_ok = self._redact_arguments(arguments, warnings, locale)

        purpose = self._resolve_purpose(policy, request.purpose_id, locale)
        tool_text = f"{request.tool}\n{_canonical(redacted_arguments)}"
        classification = classifier.classify(tool_text)

        risk: RiskLevel = classification.risk_level
        if request.risk_tier is not None:
            risk = escalate_risk(risk, request.risk_tier)
        if purpose is not None:
            risk = escalate_risk(risk, purpose.risk_level)

        matched_rule = next((rule for rule, pattern in rules if pattern.search(request.tool)), None)
        if matched_rule is not None:
            risk = escalate_risk(risk, matched_rule.risk_level)

        legal_references = list(classification.legal_references)
        if matched_rule is not None and matched_rule.legal_reference:
            legal_references = [matched_rule.legal_reference, *legal_references]
        if purpose is not None:
            legal_references.append(purpose.legal_basis)
        legal_references = list(dict.fromkeys(legal_references))

        rule_id: str | None = None
        policy_reason = ""
        if risk == "prohibited":
            decision: ToolDecision = "BLOCK"
            rule_id = classification.rule_ids[0] if classification.rule_ids else None
            policy_reason = "Prohibited practice under Art. 5 (risk tier override or classifier)."
        elif matched_rule is not None:
            decision = matched_rule.decision
            rule_id = matched_rule.id
            policy_reason = matched_rule.reason
        elif risk == "high_risk":
            decision = policy.tools.high_risk_decision
            policy_reason = "High-risk tool context requires the configured review decision."
        else:
            decision = policy.tools.default_decision
        if request.require_approval and decision == "ALLOW":
            decision = "REQUIRE_APPROVAL"

        ticket_id: str | None = None
        if decision == "REQUIRE_APPROVAL":
            ticket_id = uuid.uuid4().hex
            await self._approvals.open_ticket(
                ticket_id=ticket_id,
                request_id=request_id,
                source="tool",
                action=f"tool:{request.tool}"[:128],
                risk_level=risk,
                locale=locale,
                purpose_id=request.purpose_id,
                agent_role=request.agent_role,
                reason=policy_reason or request.reason or "",
                details={
                    "tool": request.tool,
                    "arguments": redacted_arguments if redaction_ok else None,
                    "rule_id": rule_id,
                    "agent_role": request.agent_role,
                },
                waiting=False,
                tenant_id=tenant_id,
            )

        message = self._translator.translate(
            _DECISION_MESSAGE_KEYS[decision],
            locale=locale,
            ticket_id=ticket_id or "-",
        )
        audit_payload: dict[str, Any] = {
            "request_id": request_id,
            "tenant_id": tenant_id,
            "tool": request.tool,
            "agent_role": request.agent_role,
            "decision": decision,
            "risk_level": risk,
            "rule_id": rule_id,
            "legal_references": legal_references,
            "redaction_count": redaction_count,
            "arguments_sha256": hashlib.sha256(_canonical(redacted_arguments).encode()).hexdigest(),
            "arguments_withheld": not redaction_ok,
            "ticket_id": ticket_id,
            "adapter_warnings": warnings,
        }
        if redaction_ok:
            audit_payload["redacted_arguments"] = redacted_arguments
        record = await self._audit_or_fail(
            "tool_evaluated",
            audit_payload,
            request_id=request_id,
            locale=locale,
            risk_level=risk,
            tenant_id=tenant_id,
        )
        if self._metrics is not None:
            self._metrics.tool_evaluations.labels(decision=decision).inc()
            if redaction_count:
                self._metrics.pii_redactions.inc(redaction_count)
        return ToolEvaluateResponse(
            request_id=request_id,
            locale=locale,
            tool=request.tool,
            agent_role=request.agent_role,
            decision=decision,
            risk_level=risk,
            rule_id=rule_id,
            message=message,
            policy_reason=policy_reason,
            legal_references=legal_references,
            redacted_arguments=redacted_arguments if redaction_ok else None,
            redaction_count=redaction_count,
            ticket_id=ticket_id,
            audit_seq=record.seq if record else None,
            audit_hash=record.event_hash if record else None,
            adapter_warnings=warnings,
        )

    def _resolve_purpose(self, policy: PolicyConfig, purpose_id: str | None, locale: str) -> Any:
        if purpose_id is None:
            return None
        purpose = policy.purpose(purpose_id)
        if purpose is None:
            raise PurposeError(
                params={"purpose_id": purpose_id},
                details={"purpose_id": purpose_id},
                locale=locale,
            )
        return purpose

    def _redact_arguments(
        self, arguments: dict[str, Any], warnings: list[str], locale: str
    ) -> tuple[dict[str, Any], int, bool]:
        slots: list[tuple[Any, Any]] = []

        def collect(node: Any) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if isinstance(value, str):
                        slots.append((node, key))
                    else:
                        collect(value)
            elif isinstance(node, list):
                for index, value in enumerate(node):
                    if isinstance(value, str):
                        slots.append((node, index))
                    else:
                        collect(value)

        collect(arguments)
        adapter = self._adapters.pii
        if not self._pii.enabled:
            return arguments, 0, False
        if not slots:
            return arguments, 0, True
        try:
            texts, mapping = adapter.redact_many([node[key] for node, key in slots])
        except AdapterError as exc:
            exc.locale = exc.locale or locale
            if adapter.fail_mode == "closed":
                raise
            warnings.append(f"pii: {exc.code} ({exc.details.get('detail') or exc.code})")
            _logger.warning("tool_arguments_left_unredacted", code=exc.code)
            return arguments, 0, False
        for (node, key), text in zip(slots, texts, strict=True):
            node[key] = text
        return arguments, len(mapping), True

    async def _audit_or_fail(
        self,
        event_type: str,
        payload: dict[str, Any],
        *,
        request_id: str,
        locale: str,
        risk_level: str,
        tenant_id: str = "default",
    ) -> Any:
        if not self._audit.enabled:
            return None
        try:
            return await self._audit.append(
                event_type,
                payload,
                request_id=request_id,
                locale=locale,
                risk_level=risk_level,
                tenant_id=tenant_id,
            )
        except Exception as exc:  # audit is mandatory, any failure fails closed
            # Never echo raw exception text: database errors can include bound parameters (and content).
            _logger.error("audit_write_failed", event_type=event_type, error_type=type(exc).__name__, request_id=request_id)
            raise AuditIntegrityError(
                details={"event_type": event_type, "detail": "audit append failed"}, locale=locale
            ) from exc
