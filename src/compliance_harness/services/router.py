from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx
import structlog

from compliance_harness.config import PolicyConfig, Purpose, RiskLevel
from compliance_harness.core.classifier import RiskClassifier, escalate_risk
from compliance_harness.core.exceptions import (
    AdapterError,
    ApprovalDeniedError,
    ApprovalPendingError,
    AuditIntegrityError,
    ComplianceError,
    GroundingError,
    PolicyViolationError,
    PurposeError,
    UpstreamError,
)
from compliance_harness.core.models import (
    ApprovalInfo,
    ChatCompletionChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    ComplianceInfo,
    RagVerdict,
    RequestMetadata,
)
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry, OptionalAdapter
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.telemetry.audit import AuditLog

_logger = structlog.get_logger("compliance_harness.router")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class UpstreamResult:
    content: str
    model: str
    response_id: str | None
    usage: dict[str, Any] | None
    finish_reason: str | None


class UpstreamClient:
    """Minimal OpenAI-compatible client for the downstream model endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._client = httpx.AsyncClient(timeout=timeout_seconds, transport=transport)

    async def chat(self, payload: Mapping[str, Any]) -> UpstreamResult:
        if not self.base_url:
            raise UpstreamError("upstream.base_url is not configured")
        headers = {"content-type": "application/json"}
        if self._api_key:
            headers["authorization"] = f"Bearer {self._api_key}"
        try:
            response = await self._client.post(f"{self.base_url}/chat/completions", json=dict(payload), headers=headers)
        except httpx.TimeoutException as exc:
            raise UpstreamError(f"timeout after {self._timeout_seconds}s") from exc
        except httpx.HTTPError as exc:
            raise UpstreamError(str(exc)) from exc
        if response.status_code >= 400:
            raise UpstreamError(f"upstream returned HTTP {response.status_code}")
        try:
            body = response.json()
            choice = body["choices"][0]
            content = choice["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("message content is not a string")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise UpstreamError(f"invalid upstream response: {exc}") from exc
        usage = body.get("usage")
        return UpstreamResult(
            content=content,
            model=str(body.get("model") or payload.get("model") or "unknown"),
            response_id=body.get("id") if isinstance(body.get("id"), str) else None,
            usage=usage if isinstance(usage, dict) else None,
            finish_reason=choice.get("finish_reason") if isinstance(choice.get("finish_reason"), str) else None,
        )

    async def aclose(self) -> None:
        await self._client.aclose()


class ComplianceRouter:
    """End-to-end compliance pipeline for chat completions:

    locale -> classify -> block prohibited -> human approval -> PII redaction -> upstream call ->
    PII restoration -> RAG grounding gate -> transparency disclosure -> hash-chained audit record.
    """

    def __init__(
        self,
        *,
        policy: PolicyConfig,
        classifier: RiskClassifier,
        adapters: AdapterRegistry,
        pii: PIIShieldService,
        audit: AuditLog,
        upstream: UpstreamClient,
        transparency: TransparencyService,
        translator: Translator,
        approvals: ApprovalService | None = None,
    ) -> None:
        self._policy = policy
        self._classifier = classifier
        self._adapters = adapters
        self._pii = pii
        self._audit = audit
        self._upstream = upstream
        self._transparency = transparency
        self._translator = translator
        self._approvals = approvals

    async def handle_chat(
        self,
        request: ChatCompletionRequest,
        *,
        request_id: str,
        accept_language: str | None = None,
        header_purpose: str | None = None,
        header_locale: str | None = None,
    ) -> ChatCompletionResponse:
        metadata = request.metadata or RequestMetadata()
        locale = self._translator.negotiate(accept_language, metadata.locale or header_locale)
        warnings: list[str] = []
        model_name = request.model or self._policy.upstream.default_model

        prompt_text = "\n".join(message.content for message in request.messages)
        classification = self._classifier.classify(prompt_text)
        purpose = self._resolve_purpose(metadata.purpose_id or header_purpose, locale=locale)

        risk: RiskLevel = classification.risk_level
        if purpose is not None:
            risk = escalate_risk(risk, purpose.risk_level)
        legal_references = list(classification.legal_references)
        if purpose is not None:
            legal_references = list(dict.fromkeys([*legal_references, purpose.legal_basis]))
        rule_ids = classification.rule_ids

        if risk == "prohibited":
            await self._audit_or_fail(
                "policy_blocked",
                {
                    "request_id": request_id,
                    "risk_level": risk,
                    "category": classification.category,
                    "rule_ids": rule_ids,
                    "purpose_id": purpose.id if purpose else None,
                    "model": model_name,
                },
                request_id=request_id,
                locale=locale,
                risk_level=risk,
            )
            raise PolicyViolationError(
                params={"rule_ids": ", ".join(rule_ids) or classification.category},
                details={
                    "risk_level": risk,
                    "category": classification.category,
                    "rule_ids": rule_ids,
                    "legal_references": legal_references,
                    "purpose_id": purpose.id if purpose else None,
                },
                locale=locale,
            )

        approval_info = await self._maybe_request_approval(
            request_id=request_id,
            locale=locale,
            model_name=model_name,
            risk=risk,
            category=classification.category,
            rule_ids=rule_ids,
            purpose_id=purpose.id if purpose else None,
            metadata=metadata,
            warnings=warnings,
        )

        messages_out = [
            {key: value for key, value in {"role": message.role, "content": message.content, "name": message.name}.items() if value is not None}
            for message in request.messages
        ]
        mapping: dict[str, str] = {}
        redaction_count = 0
        if self._pii.enabled:
            try:
                messages_out, mapping, redaction_count = self._pii.redact_messages(messages_out)
            except AdapterError as exc:
                if self._handle_adapter_failure(self._adapters.pii, exc, warnings, locale=locale):
                    raise

        payload: dict[str, Any] = {"model": model_name, "messages": messages_out, "stream": False}
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        try:
            upstream_result = await self._upstream.chat(payload)
        except UpstreamError as exc:
            await self._audit_or_fail(
                "upstream_error",
                {"request_id": request_id, "model": model_name, "detail": exc.details.get("detail")},
                request_id=request_id,
                locale=locale,
                risk_level=risk,
            )
            raise

        content = upstream_result.content
        restored = False
        if mapping and self._policy.adapters.pii.restore_in_response:
            try:
                content, restored = self._pii.restore_text(content, mapping)
            except AdapterError as exc:
                if self._handle_adapter_failure(self._adapters.pii, exc, warnings, locale=locale):
                    raise

        rag_verdict = None
        if metadata.rag_chunks is not None and self._adapters.rag.enabled:
            rag_verdict = await self._evaluate_grounding(
                request_id=request_id,
                locale=locale,
                risk=risk,
                answer=content,
                chunks=list(metadata.rag_chunks),
                warnings=warnings,
            )

        synthetic = classification.category == "art50_synthetic_content"
        notice = self._transparency.disclosure(locale, synthetic=synthetic)

        audit_payload: dict[str, Any] = {
            "request_id": request_id,
            "model": model_name,
            "upstream_model": upstream_result.model,
            "risk_level": risk,
            "category": classification.category,
            "rule_ids": rule_ids,
            "legal_references": legal_references,
            "purpose_id": purpose.id if purpose else None,
            "subject_id": metadata.subject_id,
            "locale": locale,
            "pii_redaction_count": redaction_count,
            "pii_restored": restored,
            "rag": rag_verdict.model_dump() if rag_verdict else None,
            "approval": approval_info.model_dump() if approval_info else None,
            "transparency_notice": notice,
            "adapter_warnings": warnings,
            "prompt_sha256": _sha256("\n".join(str(message.get("content", "")) for message in messages_out)),
            "response_sha256": _sha256(content),
        }
        if self._policy.audit.store_content:
            audit_payload["prompt_content"] = messages_out
            audit_payload["response_content"] = content

        record = await self._audit_or_fail(
            "chat_completion",
            audit_payload,
            request_id=request_id,
            locale=locale,
            risk_level=risk,
        )

        compliance = ComplianceInfo(
            request_id=request_id,
            locale=locale,
            risk_level=risk,
            category=classification.category,
            rule_ids=rule_ids,
            legal_references=legal_references,
            purpose_id=purpose.id if purpose else None,
            purpose_legal_basis=purpose.legal_basis if purpose else None,
            dpia_required=purpose.requires_dpia if purpose else False,
            human_oversight=purpose.human_oversight if purpose else False,
            pii_redaction_count=redaction_count,
            pii_restored=restored,
            rag=rag_verdict,
            approval=approval_info,
            transparency_notice=notice,
            audit_seq=record.seq if record else None,
            audit_hash=record.event_hash if record else None,
            adapter_warnings=warnings,
        )
        return ChatCompletionResponse(
            id=upstream_result.response_id or f"chatcmpl-{request_id}",
            created=int(time.time()),
            model=upstream_result.model,
            choices=[
                ChatCompletionChoice(
                    message=ChatMessage(role="assistant", content=content),
                    finish_reason=upstream_result.finish_reason or "stop",
                )
            ],
            usage=upstream_result.usage,
            compliance=compliance,
        )

    def _resolve_purpose(self, purpose_id: str | None, *, locale: str) -> Purpose | None:
        if purpose_id is None:
            return None
        purpose = self._policy.purpose(purpose_id)
        if purpose is None:
            raise PurposeError(
                params={"purpose_id": purpose_id},
                details={"purpose_id": purpose_id},
                locale=locale,
            )
        return purpose

    async def _maybe_request_approval(
        self,
        *,
        request_id: str,
        locale: str,
        model_name: str,
        risk: RiskLevel,
        category: str,
        rule_ids: list[str],
        purpose_id: str | None,
        metadata: RequestMetadata,
        warnings: list[str],
    ) -> ApprovalInfo | None:
        hitl_config = self._policy.adapters.hitl
        if not hitl_config.enabled:
            return None
        risk_triggered = risk in hitl_config.approval_required_risks
        if not (risk_triggered or metadata.require_approval):
            return None
        args = {
            "model": model_name,
            "risk_level": risk,
            "category": category,
            "rule_ids": rule_ids,
            "purpose_id": purpose_id,
            "request_id": request_id,
        }
        reason = f"Human approval required for {risk} AI Act request"
        # The ticket id doubles as the agent-approval request id so the API can release the waiting request.
        ticket_id = uuid.uuid4().hex
        if self._approvals is not None:
            await self._approvals.open_ticket(
                ticket_id=ticket_id,
                request_id=request_id,
                source="chat",
                action="chat.completion",
                risk_level=risk,
                locale=locale,
                purpose_id=purpose_id,
                model=model_name,
                reason=reason,
                details={"category": category, "rule_ids": rule_ids},
                waiting=True,
            )
        try:
            outcome = await asyncio.to_thread(
                self._adapters.hitl.request,
                "chat.completion",
                args,
                reason,
                ticket_id,
            )
        except AdapterError as exc:
            if self._approvals is not None:
                await self._approvals.close_unavailable(ticket_id, exc.details.get("detail") or exc.code)
            if self._handle_adapter_failure(self._adapters.hitl, exc, warnings, locale=locale):
                raise
            return ApprovalInfo(status="failed_open")
        approval_id = outcome.request_id or ticket_id
        if outcome.status in ("approved", "denied") and self._approvals is not None:
            await self._approvals.record_outcome(
                ticket_id,
                approved=outcome.status == "approved",
                approver=outcome.approver,
                comment=outcome.comment,
            )
        if outcome.status == "pending":
            await self._audit_or_fail(
                "approval_pending",
                {"request_id": request_id, "approval_id": approval_id, "risk_level": risk, "purpose_id": purpose_id},
                request_id=request_id,
                locale=locale,
                risk_level=risk,
            )
            raise ApprovalPendingError(
                params={"approval_id": approval_id},
                details={
                    "approval_id": approval_id,
                    "risk_level": risk,
                    "legal_references": ["Art. 14 Regulation (EU) 2024/1689"],
                },
                locale=locale,
            )
        if outcome.status == "denied":
            await self._audit_or_fail(
                "approval_denied",
                {
                    "request_id": request_id,
                    "approval_id": approval_id,
                    "risk_level": risk,
                    "approver": outcome.approver,
                    "comment": outcome.comment,
                },
                request_id=request_id,
                locale=locale,
                risk_level=risk,
            )
            raise ApprovalDeniedError(
                details={
                    "approval_id": approval_id,
                    "risk_level": risk,
                    "approver": outcome.approver,
                    "comment": outcome.comment,
                },
                locale=locale,
            )
        return ApprovalInfo(
            status="approved",
            request_id=approval_id,
            approver=outcome.approver,
            comment=outcome.comment,
        )

    async def _evaluate_grounding(
        self,
        *,
        request_id: str,
        locale: str,
        risk: RiskLevel,
        answer: str,
        chunks: list[str],
        warnings: list[str],
    ) -> RagVerdict | None:
        adapter = self._adapters.rag
        try:
            grounding = adapter.evaluate(answer, chunks)
        except AdapterError as exc:
            if self._handle_adapter_failure(adapter, exc, warnings, locale=locale):
                raise
            return None
        verdict = RagVerdict(
            score=grounding.score,
            passed=grounding.passed,
            citation_ok=grounding.citation_ok,
            ungrounded_numbers=grounding.ungrounded_numbers,
            ungrounded_urls=grounding.ungrounded_urls,
            injection_count=grounding.injection_count,
            notes=grounding.notes,
        )
        injection_block = self._policy.adapters.rag.block_on_injection and grounding.injection_count > 0
        if not grounding.passed or injection_block:
            if adapter.fail_mode == "closed":
                await self._audit_or_fail(
                    "rag_blocked",
                    {"request_id": request_id, "rag": verdict.model_dump(), "risk_level": risk},
                    request_id=request_id,
                    locale=locale,
                    risk_level=risk,
                )
                raise GroundingError(
                    params={"score": f"{grounding.score:.2f}"},
                    details={"rag": verdict.model_dump(), "risk_level": risk},
                    locale=locale,
                )
            warnings.append(f"rag: answer failed grounding gate (score={grounding.score:.2f})")
        return verdict

    def _handle_adapter_failure(
        self, adapter: OptionalAdapter, exc: AdapterError, warnings: list[str], *, locale: str
    ) -> bool:
        """Apply the adapter fail mode. Returns True when the request must stop (fail closed)."""
        exc.locale = exc.locale or locale
        if adapter.fail_mode == "closed":
            return True
        detail = exc.details.get("detail") or exc.code
        warnings.append(f"{adapter.name}: {exc.code} ({detail})")
        _logger.warning("adapter_failed_open", adapter=adapter.name, code=exc.code, detail=detail)
        return False

    async def _audit_or_fail(
        self,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        request_id: str,
        locale: str,
        risk_level: str,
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
            )
        except ComplianceError:
            raise
        except Exception as exc:
            _logger.error("audit_write_failed", event_type=event_type, error=str(exc), request_id=request_id)
            raise AuditIntegrityError(
                details={"event_type": event_type, "detail": str(exc)},
                locale=locale,
            ) from exc
