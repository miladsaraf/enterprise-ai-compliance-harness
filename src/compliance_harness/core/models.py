from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from compliance_harness.config import FailMode, RiskLevel, ToolDecision


class ChatMessage(BaseModel):
    role: str
    content: str
    name: str | None = None


class RequestMetadata(BaseModel):
    """Optional compliance metadata, accepted in the request body or via X-AI-* headers."""

    model_config = ConfigDict(extra="forbid")

    purpose_id: str | None = None
    locale: str | None = None
    rag_chunks: list[str] | None = None
    require_approval: bool = False
    subject_id: str | None = None


class ChatCompletionRequest(BaseModel):
    # OpenAI clients send extra sampling fields; unknown fields are accepted but not forwarded upstream.
    model_config = ConfigDict(extra="allow")

    model: str | None = None
    messages: list[ChatMessage] = Field(min_length=1)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    top_p: float | None = Field(default=None, ge=0.0, le=1.0)
    max_tokens: int | None = Field(default=None, ge=1)
    stream: bool = False
    user: str | None = None
    metadata: RequestMetadata | None = None


class RagVerdict(BaseModel):
    score: float
    passed: bool
    citation_ok: bool
    ungrounded_numbers: list[str] = Field(default_factory=list)
    ungrounded_urls: list[str] = Field(default_factory=list)
    injection_count: int = 0
    notes: list[str] = Field(default_factory=list)


class ApprovalInfo(BaseModel):
    status: Literal["approved", "denied", "pending", "not_required", "failed_open"]
    request_id: str | None = None
    approver: str | None = None
    comment: str | None = None


class ComplianceInfo(BaseModel):
    request_id: str
    locale: str
    risk_level: RiskLevel
    category: str
    rule_ids: list[str] = Field(default_factory=list)
    legal_references: list[str] = Field(default_factory=list)
    purpose_id: str | None = None
    purpose_legal_basis: str | None = None
    dpia_required: bool = False
    human_oversight: bool = False
    pii_redaction_count: int = 0
    pii_restored: bool = False
    rag: RagVerdict | None = None
    approval: ApprovalInfo | None = None
    transparency_notice: str = ""
    audit_seq: int | None = None
    audit_hash: str | None = None
    adapter_warnings: list[str] = Field(default_factory=list)


class ChatCompletionChoice(BaseModel):
    index: int = 0
    message: ChatMessage
    finish_reason: str | None = "stop"


class ChatCompletionResponse(BaseModel):
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: dict[str, Any] | None = None
    compliance: ComplianceInfo


class AdapterStatusModel(BaseModel):
    name: str
    package: str
    import_name: str
    enabled: bool
    installed: bool
    available: bool
    version: str | None = None
    fail_mode: FailMode
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    policy_hash: str
    policy_version: str = "1.0.0"
    default_locale: str
    supported_locales: list[str]
    audit_mode: str
    auth_mode: str = "disabled"
    rate_limit_enabled: bool = True
    adapters: list[AdapterStatusModel]


class AuthMeResponse(BaseModel):
    tenant_id: str
    role: str
    key_id: str | None = None
    name: str | None = None
    auth_mode: str = "disabled"


class PurposeRegisterEntry(BaseModel):
    id: str
    name: str
    description: str
    risk_level: RiskLevel
    legal_basis: str
    requires_dpia: bool
    human_oversight: bool
    data_categories: list[str]


class PurposeRegisterResponse(BaseModel):
    regulation: str
    title: str
    generated_at: str
    policy_hash: str
    locale: str
    purposes: list[PurposeRegisterEntry]


class AuditVerifyResponse(BaseModel):
    valid: bool
    event_count: int
    head_hash: str
    signature_mode: str
    broken_at_seq: int | None = None
    detail: str | None = None


class AuditCheckpointResponse(BaseModel):
    seq: int
    head_hash: str
    event_count: int
    timestamp: str
    policy_sha256: str
    signature_mode: str
    signature_algorithm: str | None = None
    signature: str | None = None


class WebhookDeliveryResponse(BaseModel):
    id: str
    tenant_id: str
    event: str
    url: str
    payload: dict[str, Any] = Field(default_factory=dict)
    status: Literal["pending", "delivered", "dead_letter"]
    attempts: int
    last_status_code: int | None = None
    last_error: str | None = None
    created_at: datetime
    last_attempt_at: datetime | None = None


class WebhookDeliveryListResponse(BaseModel):
    deliveries: list[WebhookDeliveryResponse]
    total: int
    limit: int
    offset: int


class ApprovalCounts(BaseModel):
    pending: int = 0
    approved: int = 0
    rejected: int = 0


class ApprovalTicketResponse(BaseModel):
    id: str
    tenant_id: str = "default"
    request_id: str | None = None
    source: str
    status: Literal["pending", "approved", "rejected"]
    action: str
    risk_level: str
    locale: str | None = None
    purpose_id: str | None = None
    model: str | None = None
    agent_role: str | None = None
    reason: str = ""
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    expires_at: datetime | None = None
    decided_at: datetime | None = None
    reviewer_id: str | None = None
    rationale: str | None = None


class ApprovalListResponse(BaseModel):
    tickets: list[ApprovalTicketResponse]
    total: int
    limit: int
    offset: int
    counts: ApprovalCounts


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_id: str = Field(min_length=1, max_length=128)
    rationale: str | None = Field(default=None, max_length=2000)


class ApprovalRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_id: str = Field(min_length=1, max_length=128)
    rationale: str = Field(min_length=1, max_length=2000)


class ApprovalDecisionResponse(BaseModel):
    ticket: ApprovalTicketResponse
    message: str
    audit_seq: int | None = None
    audit_hash: str | None = None


class ToolEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    agent_role: str | None = Field(default=None, max_length=64)
    risk_tier: RiskLevel | None = None
    locale: str | None = None
    purpose_id: str | None = None
    require_approval: bool = False
    reason: str | None = Field(default=None, max_length=500)


class ToolEvaluateResponse(BaseModel):
    request_id: str
    locale: str
    tool: str
    agent_role: str | None = None
    decision: ToolDecision
    risk_level: RiskLevel
    rule_id: str | None = None
    message: str
    policy_reason: str = ""
    legal_references: list[str] = Field(default_factory=list)
    redacted_arguments: dict[str, Any] | None = None
    redaction_count: int = 0
    ticket_id: str | None = None
    audit_seq: int | None = None
    audit_hash: str | None = None
    adapter_warnings: list[str] = Field(default_factory=list)


class PolicySimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(default="", max_length=20000)
    purpose_id: str | None = None
    locale: str | None = None
    risk_tier: RiskLevel | None = None
    rag_chunks: list[str] | None = None
    require_approval: bool = False
    tool: str | None = Field(default=None, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    record_audit: bool = False
    tenant_id: str | None = Field(default=None, max_length=64)


class PolicySimulateResponse(BaseModel):
    request_id: str
    locale: str
    tenant_id: str
    policy_hash: str
    policy_version: str
    risk_level: RiskLevel
    category: str
    rule_ids: list[str] = Field(default_factory=list)
    legal_references: list[str] = Field(default_factory=list)
    default_applied: bool = False
    purpose_id: str | None = None
    purpose_legal_basis: str | None = None
    dpia_required: bool = False
    human_oversight: bool = False
    blocked: bool = False
    approval_required: bool = False
    transparency_notice: str = ""
    synthetic_notice: bool = False
    pii_checked: bool = False
    pii_redaction_count: int = 0
    redacted_prompt_preview: str | None = None
    rag_checked: bool = False
    rag_injection_count: int = 0
    tool: str | None = None
    tool_decision: ToolDecision | None = None
    tool_rule_id: str | None = None
    tool_reason: str | None = None
    exceptions_applied: list[dict[str, str]] = Field(default_factory=list)
    recorded: bool = False
    audit_seq: int | None = None
    audit_hash: str | None = None
    adapter_warnings: list[str] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    message: str
    type: str
    code: str
    param: str | None = None
    compliance: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail
