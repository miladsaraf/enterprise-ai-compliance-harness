from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from compliance_harness.config import FailMode, RiskLevel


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
    default_locale: str
    supported_locales: list[str]
    audit_mode: str
    adapters: list[AdapterStatusModel]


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


class ErrorDetail(BaseModel):
    message: str
    type: str
    code: str
    param: str | None = None
    compliance: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail
