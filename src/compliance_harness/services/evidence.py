from __future__ import annotations

import hashlib
import hmac
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from compliance_harness import __version__
from compliance_harness.config import PolicyConfig
from compliance_harness.core.exceptions import ReportUnavailableError
from compliance_harness.i18n import Translator
from compliance_harness.services.adapters import AdapterRegistry
from compliance_harness.services.approvals import ApprovalService
from compliance_harness.services.register import build_purpose_register
from compliance_harness.services.reports import build_cbom, build_ropa
from compliance_harness.telemetry.audit import AuditLog, canonical_json

BUNDLE_SCHEMA_VERSION = "1.0"
_MAX_BUNDLE_ENTRIES = 256
_MAX_BUNDLE_UNCOMPRESSED_BYTES = 64 * 1024 * 1024


def _unsafe_member_name(name: str) -> bool:
    """Reject absolute paths, drive letters, backslashes, NUL bytes and directory traversal segments."""
    if not name or "\x00" in name or "\\" in name:
        return True
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return True
    return any(part in ("", ".", "..") for part in name.split("/"))

BUNDLE_FILES: tuple[str, ...] = (
    "manifest.json",
    "annex_iv_technical_doc.md",
    "art49_register.json",
    "audit_chain.jsonl",
    "audit_verification.json",
    "cbom_cyclonedx.json",
    "ropa_article30.json",
    "fria_checklist_template.md",
    "DISCLAIMER.md",
)

_DISCLAIMER = """# Disclaimer

This compliance evidence pack is a technical artifact. It contains runtime
configuration, hash-chained audit evidence and control status assembled from
the running Enterprise AI Compliance Harness instance.

It is **not** legal advice, a legal opinion, or a regulatory certification.
Automated technical controls support, but do not replace, a conformity
assessment, a data protection impact assessment, a fundamental rights impact
assessment, or the judgement of qualified legal counsel and supervisory
authorities. Verify all statements against your own records before filing or
sharing them with a regulator, auditor or customer.
"""

_FRIA_CHECKLIST = """# Fundamental Rights Impact Assessment (FRIA) starter checklist

Template for Art. 27 of Regulation (EU) 2024/1689. Complete every item with
evidence from your deployment and have it reviewed by your legal and compliance
functions. This template is a starting point, not legal advice.

## 1. System and process description
- [ ] Describe the AI system, its provider, model and version.
- [ ] Describe the business process that uses the system.
- [ ] Document the categories of affected persons and groups.

## 2. Intended purpose and scope
- [ ] State the registered purpose(s) and legal basis (see `art49_register.json`).
- [ ] Define the geographic scope and period of use.
- [ ] Confirm the system is not used for any Art. 5 prohibited practice.

## 3. Risks to fundamental rights
- [ ] Identify risks to health, safety, equality, non-discrimination, privacy and data protection.
- [ ] Assess risks of bias, misrepresentation, manipulation and lack of transparency.
- [ ] Document the likelihood, severity and affected groups for each risk.

## 4. Human oversight and governance
- [ ] Describe the human oversight measures (see the approval queue and Art. 14 controls).
- [ ] Name the responsible persons and escalation paths.
- [ ] Confirm that affected persons receive an explanation of individual decision-making where required.

## 5. Mitigation measures
- [ ] List technical controls (risk rules, PII redaction, grounding gates, tool governance).
- [ ] List organisational controls (training, instructions, review cadence).
- [ ] Define internal governance and complaint mechanisms.

## 6. Monitoring and review
- [ ] Define metrics and audit review intervals.
- [ ] Record the date of the next review and the record owner.
- [ ] Attach evidence exports and verification results from this pack.

## Sign-off

| Role | Name | Date | Signature |
| --- | --- | --- | --- |
| Deployer management | | | |
| Data protection officer | | | |
| Legal counsel | | | |
"""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign_manifest(manifest: dict[str, Any], signing_key: str) -> str:
    body = {key: value for key, value in manifest.items() if key != "signature"}
    return hmac.new(
        signing_key.encode("utf-8"), canonical_json(body).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _render_annex_iv(
    *,
    settings: PolicyConfig,
    register_data: dict[str, Any],
    adapters: AdapterRegistry,
    verification: dict[str, Any],
    hitl_counts: dict[str, int],
    tenant_id: str,
    generated_at: str,
) -> str:
    lines = [
        "# Annex IV technical documentation (draft)",
        "",
        f"- **Document status:** automatically assembled from live runtime state at {generated_at}",
        f"- **Tenant:** `{tenant_id}`",
        f"- **Service version:** {__version__}",
        "",
        "## 1. General description of the AI system",
        "",
        f"- **System name:** {settings.system.name}",
        f"- **Role of the operator:** {settings.system.role}",
        f"- **Description:** {settings.system.description}",
        f"- **Policy version:** {settings.policy_version}",
        f"- **Policy SHA-256:** `{settings.policy_hash}`",
        "",
        "## 2. Risk classification rules",
        "",
        "| Rule id | Risk level | Category | Legal reference |",
        "| --- | --- | --- | --- |",
    ]
    for rule in sorted(settings.rules, key=lambda item: item.id):
        lines.append(f"| {rule.id} | {rule.risk_level} | {rule.category} | {rule.legal_reference} |")
    lines += [
        "",
        "## 3. Purpose register (Art. 6(3) / Art. 49)",
        "",
        "| Purpose id | Risk level | Legal basis | DPIA | Oversight |",
        "| --- | --- | --- | --- | --- |",
    ]
    for purpose in register_data.get("purposes", []):
        lines.append(
            f"| {purpose['id']} | {purpose['risk_level']} | {purpose['legal_basis']} | "
            f"{purpose['requires_dpia']} | {purpose['human_oversight']} |"
        )
    lines += [
        "",
        "## 4. Technical controls and adapter status",
        "",
        "| Adapter | Package | Version | Enabled | Available | Fail mode |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for status in adapters.statuses():
        lines.append(
            f"| {status.name} | {status.package} | {status.version or '-'} | {status.enabled} | "
            f"{status.available} | {status.fail_mode} |"
        )
    lines += [
        "",
        "## 5. Human oversight (Art. 14)",
        "",
        f"- Pending tickets: {hitl_counts.get('pending', 0)}",
        f"- Approved tickets: {hitl_counts.get('approved', 0)}",
        f"- Rejected tickets: {hitl_counts.get('rejected', 0)}",
        "- Approval decisions are recorded as `APPROVED` / `REJECTED` events in the audit chain.",
        "",
        "## 6. Documented Art. 6(3) exceptions",
        "",
    ]
    if settings.exceptions:
        for record in settings.exceptions:
            state = "active" if record.active else "inactive"
            lines.append(
                f"- `{record.id}` ({state}) — {record.system_or_purpose}: {record.justification} "
                f"[{record.legal_basis}; approved by {record.approved_by} on {record.date}]"
            )
    else:
        lines.append("- No exception records are configured in the active policy.")
    lines += [
        "",
        "## 7. Record-keeping and audit (Art. 12)",
        "",
        f"- Audit chain valid: {verification.get('valid')}",
        f"- Recorded events (chain): {verification.get('event_count')}",
        f"- Chain head hash: `{verification.get('head_hash')}`",
        f"- Signature mode: {verification.get('signature_mode')}",
        "- Full hash-only export for this tenant is included as `audit_chain.jsonl`.",
        "- Verification summary is included as `audit_verification.json`.",
        "",
        "## 8. Data protection controls",
        "",
        "- Input PII and secrets are redacted before inference and restored after inference when enabled.",
        "- Audit records store SHA-256 digests and compliance metadata, not raw prompts or answers, by default.",
        "",
        "## 9. Attached evidence",
        "",
        "- `art49_register.json` — purpose register export.",
        "- `audit_chain.jsonl` + `audit_verification.json` — tamper-evident audit evidence.",
        "- `cbom_cyclonedx.json` — cryptographic bill of materials when the PQC adapter is active.",
        "- `ropa_article30.json` — GDPR Art. 30 Record of Processing Activities for this tenant.",
        "- `fria_checklist_template.md` — fundamental rights impact assessment starter checklist.",
        "",
        "> This document is an automatically assembled draft from runtime configuration",
        "> and evidence. It is not legal advice or a conformity certification.",
        "",
    ]
    return "\n".join(lines)


async def build_evidence_bundle(
    *,
    settings: PolicyConfig,
    translator: Translator,
    adapters: AdapterRegistry,
    audit: AuditLog,
    approvals: ApprovalService,
    locale: str,
    tenant_id: str = "default",
    signing_key: str | None = None,
) -> bytes:
    now = datetime.now(UTC).isoformat()
    verification = await audit.verify()
    events, total_events, _chain_verification = await audit.export(limit=100_000, offset=0, tenant_id=tenant_id)
    hitl_counts = await approvals.counts(tenant_id=tenant_id)
    register = build_purpose_register(settings, translator, locale)
    register_data = register.model_dump(mode="json")
    ropa_data = await build_ropa(
        settings=settings,
        translator=translator,
        audit=audit,
        locale=locale,
        tenant_id=tenant_id,
    )

    try:
        cbom: dict[str, Any] = build_cbom(adapters)
        cbom["evidence_status"] = "available"
    except ReportUnavailableError:
        cbom = {
            "status": "unavailable",
            "adapter": "pqc",
            "package": "pqc-cbom-scan",
            "note": "pqc-cbom-scan is not installed or disabled; no CBOM could be produced for this bundle.",
            "created_at": now,
        }

    verification_data = {
        "tenant_id": tenant_id,
        "generated_at": now,
        "verification": {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "head_hash": verification.head_hash,
            "signature_mode": verification.signature_mode,
            "broken_at_seq": verification.broken_at_seq,
            "detail": verification.detail,
        },
        "tenant_event_count": total_events,
    }

    files: dict[str, bytes] = {
        "annex_iv_technical_doc.md": _render_annex_iv(
            settings=settings,
            register_data=register_data,
            adapters=adapters,
            verification={
                "valid": verification.valid,
                "event_count": verification.event_count,
                "head_hash": verification.head_hash,
                "signature_mode": verification.signature_mode,
            },
            hitl_counts=hitl_counts,
            tenant_id=tenant_id,
            generated_at=now,
        ).encode("utf-8"),
        "art49_register.json": json.dumps(register_data, indent=2, ensure_ascii=False).encode("utf-8"),
        "audit_chain.jsonl": (
            "\n".join(json.dumps(event, ensure_ascii=False, sort_keys=True) for event in events) + ("\n" if events else "")
        ).encode("utf-8"),
        "audit_verification.json": json.dumps(verification_data, indent=2, ensure_ascii=False).encode("utf-8"),
        "cbom_cyclonedx.json": json.dumps(cbom, indent=2, ensure_ascii=False).encode("utf-8"),
        "ropa_article30.json": json.dumps(ropa_data, indent=2, ensure_ascii=False).encode("utf-8"),
        "fria_checklist_template.md": _FRIA_CHECKLIST.encode("utf-8"),
        "DISCLAIMER.md": _DISCLAIMER.encode("utf-8"),
    }

    manifest: dict[str, Any] = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle": "compliance_evidence_pack",
        "generated_at": now,
        "service_version": __version__,
        "tenant_id": tenant_id,
        "locale": locale,
        "policy_sha256": settings.policy_hash,
        "policy_version": settings.policy_version,
        "system": {
            "name": settings.system.name,
            "role": settings.system.role,
            "description": settings.system.description,
        },
        "audit": {
            "valid": verification.valid,
            "event_count": verification.event_count,
            "tenant_event_count": total_events,
            "head_hash": verification.head_hash,
            "signature_mode": verification.signature_mode,
        },
        "hitl": hitl_counts,
        "files": {
            name: {"sha256": _sha256_bytes(data), "size": len(data)} for name, data in sorted(files.items())
        },
    }
    if signing_key:
        manifest["signature"] = {
            "algorithm": "hmac-sha256",
            "value": sign_manifest(manifest, signing_key),
        }
    else:
        manifest["signature"] = None
    files["manifest.json"] = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            archive.writestr(name, files[name])
    return buffer.getvalue()


def verify_evidence_bundle(data: bytes, *, signing_key: str | None = None) -> dict[str, Any]:
    """Verify a compliance evidence pack: file checksums, manifest structure and optional HMAC signature."""
    result: dict[str, Any] = {
        "valid": False,
        "manifest_schema_version": None,
        "generated_at": None,
        "tenant_id": None,
        "policy_sha256": None,
        "files_verified": [],
        "missing": [],
        "mismatched": [],
        "unlisted": [],
        "unsafe_paths": [],
        "signature": "not_present",
        "signature_mode": "none",
        "errors": [],
    }
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        result["errors"].append(f"not a valid ZIP archive: {exc}")
        return result
    with archive:
        members = archive.namelist()
        if len(members) > _MAX_BUNDLE_ENTRIES:
            result["errors"].append(f"archive has too many entries ({len(members)} > {_MAX_BUNDLE_ENTRIES})")
            return result
        if sum(info.file_size for info in archive.infolist()) > _MAX_BUNDLE_UNCOMPRESSED_BYTES:
            result["errors"].append("archive exceeds the maximum uncompressed size")
            return result
        if len(members) != len(set(members)):
            result["errors"].append("archive contains duplicate member names")
            return result
        unsafe_members = sorted({name for name in members if _unsafe_member_name(name)})
        if unsafe_members:
            result["unsafe_paths"] = unsafe_members
            for name in unsafe_members:
                result["errors"].append(f"unsafe path in archive: {name}")
            return result
        names = set(members)
        if "manifest.json" not in names:
            result["errors"].append("manifest.json is missing")
            return result
        try:
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            result["errors"].append(f"manifest.json is not valid JSON: {exc}")
            return result
        if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
            result["errors"].append("manifest.json has no files map")
            return result
        result["manifest_schema_version"] = manifest.get("schema_version")
        result["generated_at"] = manifest.get("generated_at")
        result["tenant_id"] = manifest.get("tenant_id")
        result["policy_sha256"] = manifest.get("policy_sha256")
        if manifest.get("schema_version") != BUNDLE_SCHEMA_VERSION:
            result["errors"].append(f"unsupported manifest schema_version: {manifest.get('schema_version')!r}")

        files: dict[str, Any] = manifest["files"]
        for name in sorted(files):
            if not isinstance(name, str) or _unsafe_member_name(name):
                result["unsafe_paths"].append(str(name))
                result["errors"].append(f"unsafe path in manifest: {name!r}")
                continue
            meta = files[name]
            expected = meta.get("sha256") if isinstance(meta, dict) else None
            if name not in names:
                result["missing"].append(name)
                continue
            actual = _sha256_bytes(archive.read(name))
            if not isinstance(expected, str) or actual != expected:
                result["mismatched"].append(name)
            else:
                result["files_verified"].append(name)
        result["unlisted"] = sorted(names - set(files) - {"manifest.json"})

        signature = manifest.get("signature")
        if isinstance(signature, dict) and isinstance(signature.get("value"), str):
            result["signature_mode"] = "hmac-sha256"
            if signing_key is None:
                result["signature"] = "not_checked"
            else:
                expected_signature = sign_manifest(manifest, signing_key)
                if hmac.compare_digest(signature["value"], expected_signature):
                    result["signature"] = "valid"
                else:
                    result["signature"] = "invalid"
                    result["errors"].append("manifest signature is invalid")
        elif signature is not None:
            result["errors"].append("manifest signature is malformed")
            result["signature"] = "invalid"

    result["valid"] = (
        not result["missing"]
        and not result["mismatched"]
        and not result["unlisted"]
        and not result["unsafe_paths"]
        and result["signature"] != "invalid"
        and not result["errors"]
    )
    return result

