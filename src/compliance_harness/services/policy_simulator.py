from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from compliance_harness.config import RiskLevel, ToolDecision
from compliance_harness.core.classifier import escalate_risk
from compliance_harness.core.exceptions import AdapterError, AuthorizationError, PurposeError
from compliance_harness.core.models import PolicySimulateRequest, PolicySimulateResponse
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.services.policy_bundle import TenantPolicyRegistry
from compliance_harness.services.security import Principal
from compliance_harness.telemetry.audit import AuditLog


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


class PolicySimulator:
    """Dry-run policy simulator: deterministic classification, PII preview and Art. 14/50 decisions.

    Never calls the upstream model and never writes audit state unless record_audit is True.
    """

    def __init__(
        self,
        *,
        policies: TenantPolicyRegistry,
        adapters: AdapterRegistry,
        pii: PIIShieldService,
        transparency: TransparencyService,
        audit: AuditLog,
        translator: Translator,
    ) -> None:
        self._policies = policies
        self._adapters = adapters
        self._pii = pii
        self._transparency = transparency
        self._audit = audit
        self._translator = translator

    async def simulate(
        self,
        payload: PolicySimulateRequest,
        *,
        principal: Principal,
        request_id: str,
        locale: str,
    ) -> PolicySimulateResponse:
        tenant_id = principal.tenant_id
        if payload.tenant_id and payload.tenant_id != principal.tenant_id:
            if principal.role != "admin":
                raise AuthorizationError(role=principal.role, locale=locale)
            tenant_id = payload.tenant_id

        policy = self._policies.policy_for(tenant_id)
        classifier = self._policies.classifier_for(tenant_id)
        warnings: list[str] = []

        purpose = None
        if payload.purpose_id is not None:
            purpose = policy.purpose(payload.purpose_id)
            if purpose is None:
                raise PurposeError(
                    params={"purpose_id": payload.purpose_id},
                    details={"purpose_id": payload.purpose_id},
                    locale=locale,
                )

        text = payload.prompt
        if payload.tool:
            text = f"{text}\n{payload.tool}\n{_canonical(payload.arguments)}"
        classification = classifier.classify(text)
        risk: RiskLevel = classification.risk_level
        if purpose is not None:
            risk = escalate_risk(risk, purpose.risk_level)
        if payload.risk_tier is not None:
            risk = escalate_risk(risk, payload.risk_tier)

        rule_ids = classification.rule_ids
        legal_references = list(classification.legal_references)
        if purpose is not None:
            legal_references = list(dict.fromkeys([*legal_references, purpose.legal_basis]))

        tool_decision: ToolDecision | None = None
        tool_rule_id: str | None = None
        tool_reason: str | None = None
        if payload.tool:
            matched_rule = next(
                (
                    rule
                    for rule in policy.tools.rules
                    if re.search(rule.tool_pattern, payload.tool, re.IGNORECASE)
                ),
                None,
            )
            if matched_rule is not None:
                risk = escalate_risk(risk, matched_rule.risk_level)
                if matched_rule.legal_reference:
                    legal_references.insert(0, matched_rule.legal_reference)
            if risk == "prohibited":
                tool_decision = "BLOCK"
                tool_reason = "Prohibited practice under Art. 5 (risk tier override or classifier)."
            elif matched_rule is not None:
                tool_decision = matched_rule.decision
                tool_rule_id = matched_rule.id
                tool_reason = matched_rule.reason
            elif risk == "high_risk":
                tool_decision = policy.tools.high_risk_decision
                tool_reason = "High-risk tool context requires the configured review decision."
            else:
                tool_decision = policy.tools.default_decision
            if payload.require_approval and tool_decision == "ALLOW":
                tool_decision = "REQUIRE_APPROVAL"
        legal_references = list(dict.fromkeys(legal_references))

        exceptions_applied = [
            {
                "id": record.id,
                "system_or_purpose": record.system_or_purpose,
                "justification": record.justification,
                "legal_basis": record.legal_basis,
                "approved_by": record.approved_by,
                "date": record.date,
            }
            for record in policy.exceptions
            if record.active and (not record.rule_ids or bool(set(record.rule_ids) & set(rule_ids)))
        ]

        pii_checked = bool(self._pii.enabled and payload.prompt)
        redaction_count = 0
        redacted_preview: str | None = None
        if self._pii.enabled and payload.prompt:
            try:
                redacted_messages, _mapping, redaction_count = self._pii.redact_messages(
                    [{"role": "user", "content": payload.prompt}]
                )
                redacted_preview = str(redacted_messages[0]["content"])[:240]
            except AdapterError as exc:
                if self._adapters.pii.fail_mode == "closed":
                    exc.locale = exc.locale or locale
                    raise
                warnings.append(f"pii: {exc.code}")

        rag_checked = False
        injection_count = 0
        if payload.rag_chunks is not None and self._adapters.rag.enabled:
            rag_checked = True
            try:
                preview = self._adapters.rag.evaluate("", list(payload.rag_chunks))
                injection_count = preview.injection_count
            except AdapterError as exc:
                if self._adapters.rag.fail_mode == "closed":
                    exc.locale = exc.locale or locale
                    raise
                warnings.append(f"rag: {exc.code}")

        blocked = risk == "prohibited" or tool_decision == "BLOCK"
        hitl = policy.adapters.hitl
        approval_required = bool(
            hitl.enabled and (risk in hitl.approval_required_risks or payload.require_approval)
        ) or tool_decision == "REQUIRE_APPROVAL"
        synthetic = classification.category == "art50_synthetic_content"
        notice = self._transparency.disclosure(locale, synthetic=synthetic)

        recorded = False
        audit_seq: int | None = None
        audit_hash: str | None = None
        if payload.record_audit and self._audit.enabled:
            record = await self._audit.append(
                "policy_simulation",
                {
                    "request_id": request_id,
                    "tenant_id": tenant_id,
                    "risk_level": risk,
                    "category": classification.category,
                    "rule_ids": rule_ids,
                    "purpose_id": payload.purpose_id,
                    "blocked": blocked,
                    "approval_required": approval_required,
                    "tool": payload.tool,
                    "tool_decision": tool_decision,
                    "pii_redaction_count": redaction_count,
                    "prompt_sha256": hashlib.sha256(payload.prompt.encode("utf-8")).hexdigest(),
                },
                request_id=request_id,
                locale=locale,
                risk_level=risk,
                tenant_id=tenant_id,
            )
            recorded = record is not None
            audit_seq = record.seq if record else None
            audit_hash = record.event_hash if record else None

        return PolicySimulateResponse(
            request_id=request_id,
            locale=locale,
            tenant_id=tenant_id,
            policy_hash=policy.policy_hash,
            policy_version=policy.policy_version,
            risk_level=risk,
            category=classification.category,
            rule_ids=rule_ids,
            legal_references=legal_references,
            default_applied=classification.default_applied,
            purpose_id=purpose.id if purpose else None,
            purpose_legal_basis=purpose.legal_basis if purpose else None,
            dpia_required=purpose.requires_dpia if purpose else False,
            human_oversight=purpose.human_oversight if purpose else False,
            blocked=blocked,
            approval_required=approval_required,
            transparency_notice=notice,
            synthetic_notice=synthetic,
            pii_checked=pii_checked,
            pii_redaction_count=redaction_count,
            redacted_prompt_preview=redacted_preview,
            rag_checked=rag_checked,
            rag_injection_count=injection_count,
            tool=payload.tool,
            tool_decision=tool_decision,
            tool_rule_id=tool_rule_id,
            tool_reason=tool_reason,
            exceptions_applied=exceptions_applied,
            recorded=recorded,
            audit_seq=audit_seq,
            audit_hash=audit_hash,
            adapter_warnings=warnings,
        )
