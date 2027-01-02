from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from compliance_harness import __version__
from compliance_harness.config import PolicyConfig
from compliance_harness.core.exceptions import AdapterUnavailableError, ReportUnavailableError
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.register import build_purpose_register
from compliance_harness.telemetry.audit import AuditLog


async def build_inventory(
    *,
    settings: PolicyConfig,
    translator: Translator,
    adapters: AdapterRegistry,
    audit: AuditLog,
    approvals: ApprovalService,
    locale: str,
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """Annex IV-style system summary assembled from live runtime state (no static claims)."""
    verification = await audit.verify()
    counts = await approvals.counts(tenant_id=tenant_id)
    register = build_purpose_register(settings, translator, locale)
    return {
        "report": "inventory",
        "generated_at": datetime.now(UTC).isoformat(),
        "locale": locale,
        "tenant_id": tenant_id,
        "policy_version": settings.policy_version,
        "system": {
            "name": settings.system.name,
            "role": settings.system.role,
            "description": settings.system.description,
            "service": "enterprise-ai-compliance-harness",
            "version": __version__,
        },
        "policy_hash": settings.policy_hash,
        "adapters": [status.to_dict() for status in adapters.statuses()],
        "purposes": [entry.model_dump(mode="json") for entry in register.purposes],
        "audit": {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
            "signature_mode": verification.signature_mode,
        },
        "hitl": counts,
        "exceptions": [record.model_dump(mode="json") for record in settings.exceptions],
    }


def render_inventory_markdown(report: dict[str, Any], translator: Translator, locale: str) -> str:
    def label(key: str) -> str:
        return translator.translate(f"reports.inventory.{key}", locale=locale)

    system = report["system"]
    audit = report["audit"]
    hitl = report["hitl"]
    lines = [
        f"# {label('title')}",
        "",
        f"- **{label('generated')}**: {report['generated_at']}",
        f"- **{label('policy_hash')}**: `{report['policy_hash']}`",
        f"- **{label('system')}**: {system['name']} ({system['role']}, v{system['version']})",
        "",
        f"## {label('adapters')}",
        "",
        "| Adapter | Package | Version | Enabled | Available | Fail mode |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for adapter in report["adapters"]:
        lines.append(
            f"| {adapter['name']} | {adapter['package']} | {adapter['version'] or '-'} | "
            f"{adapter['enabled']} | {adapter['available']} | {adapter['fail_mode']} |"
        )
    lines += [
        "",
        f"## {label('purposes')}",
        "",
        "| ID | Risk level | Legal basis | DPIA | Oversight |",
        "| --- | --- | --- | --- | --- |",
    ]
    for purpose in report["purposes"]:
        lines.append(
            f"| {purpose['id']} | {purpose['risk_level']} | {purpose['legal_basis']} | "
            f"{purpose['requires_dpia']} | {purpose['human_oversight']} |"
        )
    lines += [
        "",
        f"## {label('audit')}",
        "",
        f"- valid: {audit['valid']}",
        f"- event_count: {audit['event_count']}",
        f"- head_hash: `{audit['head_hash']}`",
        f"- signature_mode: {audit['signature_mode']}",
        "",
        f"## {label('hitl')}",
        "",
        f"- pending: {hitl['pending']}",
        f"- approved: {hitl['approved']}",
        f"- rejected: {hitl['rejected']}",
        "",
    ]
    return "\n".join(lines)


async def build_audit_export(
    *, audit: AuditLog, limit: int = 200, offset: int = 0, tenant_id: str | None = None
) -> dict[str, Any]:
    events, total, verification = await audit.export(limit=limit, offset=offset, tenant_id=tenant_id)
    return {
        "report": "audit_export",
        "generated_at": datetime.now(UTC).isoformat(),
        "tenant_id": tenant_id,
        "verification": {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
            "signature_mode": verification.signature_mode,
            "broken_at_seq": verification.broken_at_seq,
            "detail": verification.detail,
        },
        "total": total,
        "limit": limit,
        "offset": offset,
        "events": events,
    }


def render_audit_export_markdown(report: dict[str, Any], translator: Translator, locale: str) -> str:
    def label(key: str) -> str:
        return translator.translate(f"reports.audit_export.{key}", locale=locale)

    verification = report["verification"]
    lines = [
        f"# {label('title')}",
        "",
        (
            f"- **{label('verification')}**: valid={verification['valid']} | events={verification['event_count']} | "
            f"mode={verification['signature_mode']}"
        ),
        f"- head_hash: `{verification['head_hash']}`",
        f"- slice: offset={report['offset']} limit={report['limit']} total={report['total']}",
        "",
        f"## {label('events')}",
        "",
        "| Seq | Type | Risk | Request | Event hash |",
        "| --- | --- | --- | --- | --- |",
    ]
    for event in report["events"]:
        lines.append(
            f"| {event['seq']} | {event['event_type']} | {event['risk_level'] or '-'} | "
            f"{event['request_id'] or '-'} | `{event['event_hash']}` |"
        )
    lines.append("")
    return "\n".join(lines)


async def build_ropa(
    *,
    settings: PolicyConfig,
    translator: Translator,
    audit: AuditLog,
    locale: str,
    tenant_id: str,
) -> dict[str, Any]:
    """GDPR Art. 30 Record of Processing Activities (RoPA), assembled from the active policy and audit state."""
    _events, tenant_event_count, verification = await audit.export(limit=1, offset=0, tenant_id=tenant_id)
    measures = [
        "Reversible PII redaction before model inference (llm-pii-shield adapter when enabled)",
        "Hash-only audit trail by default: prompts and responses are stored as SHA-256 digests, not raw text",
        "SHA-256 hash-chained audit with optional HMAC-SHA256 event signatures",
        "API key authentication with hashed keys, RBAC roles and tenant isolation",
        "Per-tenant token-bucket rate limiting and security response headers",
        "Human-in-the-loop approval queue for high-risk processing (Art. 14)",
        "RAG grounding, citation and prompt-injection gate for retrieval-augmented processing",
        "Tool-call governance with argument redaction and approval routing",
    ]
    activities: list[dict[str, Any]] = []
    for purpose in sorted(settings.purposes, key=lambda item: item.id):
        activities.append(
            {
                "id": purpose.id,
                "name": purpose.localized_name(locale, settings.default_locale),
                "description": purpose.localized_description(locale, settings.default_locale),
                "processing_purpose": purpose.localized_description(locale, settings.default_locale),
                "risk_level": purpose.risk_level,
                "legal_basis": purpose.legal_basis,
                "personal_data_categories": list(purpose.data_categories),
                "data_subject_categories": ["data subjects referenced by the registered purpose"],
                "requires_dpia": purpose.requires_dpia,
                "human_oversight": purpose.human_oversight,
                "security_measures": list(measures),
                "retention": (
                    "Configure retention in your organisation; audit records keep hashes only by default "
                    "(audit.store_content=false)."
                ),
            }
        )
    return {
        "report": "ropa",
        "schema": "gdpr_article30/v1",
        "regulation": "Regulation (EU) 2016/679 (GDPR) Article 30",
        "generated_at": datetime.now(UTC).isoformat(),
        "locale": locale,
        "tenant_id": tenant_id,
        "policy_version": settings.policy_version,
        "policy_hash": settings.policy_hash,
        "controller": {
            "name": settings.system.name,
            "role": settings.system.role,
            "description": settings.system.description,
            "contact": "Configure controller identity and data protection officer contact in your own records.",
        },
        "processing_activities": activities,
        "technical_and_organisational_measures": measures,
        "audit": {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "tenant_event_count": tenant_event_count,
            "head_hash": verification.head_hash,
            "signature_mode": verification.signature_mode,
        },
        "disclaimer": (
            "Technical record assembled from runtime configuration and hash-only audit metadata. "
            "It is not legal advice or a regulatory filing; review and complete it with your data "
            "protection officer and legal counsel before submission to a supervisory authority."
        ),
    }


def build_cbom(adapters: AdapterRegistry) -> dict[str, Any]:
    """Run the real pqc-cbom-scan over the configured scan root and return CycloneDX CBOM JSON."""
    adapter = adapters.pqc
    if not adapter.enabled:
        raise ReportUnavailableError("cbom", adapter.package)
    try:
        result = adapter.scan()
    except AdapterUnavailableError as exc:
        raise ReportUnavailableError("cbom", adapter.package) from exc
    return dict(result["cbom"])
