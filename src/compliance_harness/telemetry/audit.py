from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import structlog
from opentelemetry import trace
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from compliance_harness.core.exceptions import AuditIntegrityError
from compliance_harness.db.tables import AuditEvent
from compliance_harness.services.webhooks import WebhookDispatcher

GENESIS_HASH = "0" * 64

_MAX_APPEND_ATTEMPTS = 5
_CONTENT_KEYS = ("prompt_content", "response_content")


def configure_logging(level: str = "INFO") -> None:
    import logging

    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO), format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper(), logging.INFO)),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )


def setup_tracing(service_name: str, endpoint: str | None = None) -> bool:
    """Enable OTLP trace export when OTEL_EXPORTER_OTLP_ENDPOINT is configured. Returns True if enabled."""
    target = endpoint or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    if not target:
        return False
    try:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        return False
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=target, insecure=target.startswith("http://")))
    )
    trace.set_tracer_provider(provider)
    return True


def canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def compute_event_hash(prev_hash: str, payload: Mapping[str, Any]) -> str:
    return hashlib.sha256((prev_hash + canonical_json(payload)).encode("utf-8")).hexdigest()


def compute_signature(signing_key: str, prev_hash: str, event_hash: str, payload: Mapping[str, Any]) -> str:
    message = f"{prev_hash}|{event_hash}|{canonical_json(payload)}".encode()
    return hmac.new(signing_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


@dataclass(frozen=True, slots=True)
class AuditRecord:
    seq: int
    event_hash: str
    prev_hash: str
    signature: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AuditVerification:
    valid: bool
    event_count: int
    head_hash: str
    signature_mode: str
    broken_at_seq: int | None = None
    detail: str | None = None


_CHECKPOINT_SIGNATURE_FIELDS = (
    "seq",
    "head_hash",
    "event_count",
    "timestamp",
    "policy_sha256",
    "signature_mode",
)


def sign_checkpoint(checkpoint: Mapping[str, Any], signing_key: str) -> str:
    """HMAC-SHA256 over the canonical checkpoint fields (signature fields excluded)."""
    body = {key: checkpoint.get(key) for key in _CHECKPOINT_SIGNATURE_FIELDS}
    return hmac.new(
        signing_key.encode("utf-8"), canonical_json(body).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_audit_checkpoint(
    checkpoint: Mapping[str, Any],
    *,
    observed: Mapping[str, Any],
    signing_key: str | None = None,
) -> dict[str, Any]:
    """Compare an archived checkpoint with a live chain or evidence bundle.

    ``observed`` holds ``valid``, ``event_count`` and ``head_hash`` of the chain or bundle being
    checked. The checkpoint signature is verified when a signing key is available. The result is
    valid only when the observed chain is intact and still contains the anchored head or has
    grown past it. Truncation and full-database replacement are reported with a clear reason.
    """
    result: dict[str, Any] = {
        "valid": False,
        "reason": None,
        "signature": "not_present",
        "checkpoint": {key: checkpoint.get(key) for key in (*_CHECKPOINT_SIGNATURE_FIELDS, "signature")},
        "observed": {
            "valid": bool(observed.get("valid")),
            "event_count": int(observed.get("event_count", 0)),
            "head_hash": observed.get("head_hash"),
        },
    }
    for field in ("seq", "head_hash", "event_count", "timestamp", "policy_sha256"):
        if field not in checkpoint:
            result["reason"] = f"checkpoint is missing field: {field}"
            return result
    try:
        checkpoint_seq = int(checkpoint["seq"])
        checkpoint_events = int(checkpoint["event_count"])
    except (TypeError, ValueError):
        result["reason"] = "checkpoint seq and event_count must be integers"
        return result
    head_hash = checkpoint.get("head_hash")
    if not isinstance(head_hash, str) or len(head_hash) != 64:
        result["reason"] = "checkpoint head_hash must be a 64-character SHA-256 hex string"
        return result
    if checkpoint_seq != checkpoint_events:
        result["reason"] = "checkpoint seq must equal event_count"
        return result

    signature = checkpoint.get("signature")
    if isinstance(signature, str) and signature:
        if signing_key is None:
            result["signature"] = "not_checked"
        else:
            expected = sign_checkpoint(checkpoint, signing_key)
            if hmac.compare_digest(signature, expected):
                result["signature"] = "valid"
            else:
                result["signature"] = "invalid"
                result["reason"] = "checkpoint signature mismatch"
                return result
    elif signature is not None and signature != "":
        result["reason"] = "checkpoint signature is malformed"
        result["signature"] = "invalid"
        return result
    if checkpoint.get("signature_mode") == "hmac-sha256" and not signature:
        result["reason"] = "checkpoint is marked signed but has no signature"
        result["signature"] = "invalid"
        return result

    if not observed.get("valid"):
        result["reason"] = "observed audit chain is invalid"
        return result
    observed_events = int(observed.get("event_count", 0))
    observed_head = observed.get("head_hash")
    if observed_events < checkpoint_events:
        result["reason"] = (
            f"truncated or replaced audit log: observed {observed_events} events, "
            f"checkpoint anchors {checkpoint_events}"
        )
        return result
    if observed_events == checkpoint_events and observed_head != head_hash:
        result["reason"] = "audit head mismatch: database was replaced or rewritten at the same length"
        return result
    result["valid"] = True
    result["reason"] = "ok"
    return result


class AuditLog:
    """Concurrency-safe, append-only SHA-256 hash chain (optional HMAC signatures).

    Appends are serialised through an asyncio lock and a unique sequence constraint. The lock spans
    the read-tail and insert transaction so two concurrent writers cannot fork the chain.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        signing_key: str | None = None,
        enabled: bool = True,
        webhooks: WebhookDispatcher | None = None,
    ) -> None:
        self._sessions = session_factory
        self._signing_key = signing_key
        self.enabled = enabled
        self._webhooks = webhooks
        self._lock = asyncio.Lock()
        self._logger = structlog.get_logger("compliance_harness.audit")
        self._tracer = trace.get_tracer("compliance_harness.audit")

    @property
    def signature_mode(self) -> str:
        return "hmac-sha256" if self._signing_key else "sha256"

    async def append(
        self,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        request_id: str | None = None,
        locale: str | None = None,
        risk_level: str | None = None,
        tenant_id: str = "default",
    ) -> AuditRecord | None:
        if not self.enabled:
            return None
        # Round-trip through JSON so the stored bytes and the hashed bytes are identical.
        normalized: dict[str, Any] = json.loads(canonical_json(payload))
        async with self._lock:
            with self._tracer.start_as_current_span("audit.append") as span:
                span.set_attribute("audit.event_type", event_type)
                if request_id:
                    span.set_attribute("audit.request_id", request_id)
                last_error: IntegrityError | None = None
                for attempt in range(_MAX_APPEND_ATTEMPTS):
                    try:
                        record = await self._append_once(
                            event_type,
                            normalized,
                            request_id=request_id,
                            locale=locale,
                            risk_level=risk_level,
                            tenant_id=tenant_id,
                        )
                        break
                    except IntegrityError as exc:
                        last_error = exc
                        await asyncio.sleep(0.01 * (attempt + 1))
                else:
                    raise AuditIntegrityError(
                        details={"event_type": event_type, "detail": "audit sequence conflict"}
                    ) from last_error
        self._logger.info(
            "audit_appended",
            event_type=event_type,
            seq=record.seq,
            event_hash=record.event_hash,
            request_id=request_id,
        )
        return record

    async def _append_once(
        self,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        request_id: str | None,
        locale: str | None,
        risk_level: str | None,
        tenant_id: str,
    ) -> AuditRecord:
        async with self._sessions() as session:
            tail = (
                await session.execute(select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(1))
            ).scalar_one_or_none()
            prev_hash = tail.event_hash if tail is not None else GENESIS_HASH
            seq = tail.seq + 1 if tail is not None else 1
            event_hash = compute_event_hash(prev_hash, payload)
            signature = (
                compute_signature(self._signing_key, prev_hash, event_hash, payload)
                if self._signing_key
                else None
            )
            created_at = datetime.now(UTC)
            row = AuditEvent(
                seq=seq,
                created_at=created_at,
                tenant_id=tenant_id,
                event_type=event_type,
                request_id=request_id,
                locale=locale,
                risk_level=risk_level,
                payload=dict(payload),
                prev_hash=prev_hash,
                event_hash=event_hash,
                signature=signature,
            )
            session.add(row)
            await session.commit()
            return AuditRecord(seq=seq, event_hash=event_hash, prev_hash=prev_hash, signature=signature, created_at=created_at)

    async def verify(self) -> AuditVerification:
        async with self._sessions() as session:
            rows = (
                await session.execute(select(AuditEvent).order_by(AuditEvent.seq.asc()))
            ).scalars().all()
        previous_hash = GENESIS_HASH
        expected_seq = 1
        for row in rows:
            payload = row.payload if isinstance(row.payload, dict) else json.loads(row.payload)
            if row.seq != expected_seq:
                return self._invalid(len(rows), row.event_hash, row.seq, "sequence gap")
            if row.prev_hash != previous_hash:
                return self._invalid(len(rows), row.event_hash, row.seq, "previous hash mismatch")
            if compute_event_hash(row.prev_hash, payload) != row.event_hash:
                return self._invalid(len(rows), row.event_hash, row.seq, "event hash mismatch")
            if self._signing_key:
                expected_signature = compute_signature(self._signing_key, row.prev_hash, row.event_hash, payload)
                if not hmac.compare_digest(row.signature or "", expected_signature):
                    return self._invalid(len(rows), row.event_hash, row.seq, "signature mismatch")
            previous_hash = row.event_hash
            expected_seq += 1
        head_hash = rows[-1].event_hash if rows else GENESIS_HASH
        return AuditVerification(
            valid=True,
            event_count=len(rows),
            head_hash=head_hash,
            signature_mode=self.signature_mode,
        )

    async def checkpoint(self, *, policy_sha256: str | None = None) -> dict[str, Any]:
        """Build a signed audit checkpoint that anchors the chain head outside the database."""
        verification = await self.verify()
        checkpoint: dict[str, Any] = {
            "seq": verification.event_count,
            "head_hash": verification.head_hash,
            "event_count": verification.event_count,
            "timestamp": datetime.now(UTC).isoformat(),
            "policy_sha256": policy_sha256 or "",
            "signature_mode": self.signature_mode,
            "signature_algorithm": "hmac-sha256" if self._signing_key else None,
            "signature": None,
        }
        if self._signing_key:
            checkpoint["signature"] = sign_checkpoint(checkpoint, self._signing_key)
        return checkpoint

    async def export(
        self,
        *,
        limit: int = 200,
        offset: int = 0,
        tenant_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], int, AuditVerification]:
        """Export a hash-only slice of the audit trail plus full-chain verification.

        tenant_id filters the exported events and total; chain verification stays global.
        """
        async with self._sessions() as session:
            count_query = select(func.count()).select_from(AuditEvent)
            rows_query = select(AuditEvent).order_by(AuditEvent.seq.asc())
            if tenant_id is not None:
                count_query = count_query.where(AuditEvent.tenant_id == tenant_id)
                rows_query = rows_query.where(AuditEvent.tenant_id == tenant_id)
            total = int((await session.execute(count_query)).scalar_one())
            rows = (await session.execute(rows_query.limit(limit).offset(offset))).scalars().all()
        verification = await self.verify()
        events: list[dict[str, Any]] = []
        for row in rows:
            payload = row.payload if isinstance(row.payload, dict) else json.loads(row.payload)
            # Content keys are stripped defensively so exports stay hash-only even if store_content was enabled.
            exported_payload = {
                key: value for key, value in payload.items() if key not in _CONTENT_KEYS
            }
            events.append(
                {
                    "seq": row.seq,
                    "created_at": row.created_at.isoformat(),
                    "tenant_id": row.tenant_id,
                    "event_type": row.event_type,
                    "request_id": row.request_id,
                    "locale": row.locale,
                    "risk_level": row.risk_level,
                    "payload": exported_payload,
                    "prev_hash": row.prev_hash,
                    "event_hash": row.event_hash,
                    "signature": row.signature,
                }
            )
        return events, total, verification

    def _invalid(self, count: int, head_hash: str, seq: int, detail: str) -> AuditVerification:
        self._logger.warning("audit_verification_failed", seq=seq, detail=detail)
        if self._webhooks is not None:
            self._webhooks.emit(
                "audit.tamper_detected",
                {
                    "seq": seq,
                    "event_count": count,
                    "head_hash": head_hash,
                    "detail": detail,
                    "signature_mode": self.signature_mode,
                },
            )
        return AuditVerification(
            valid=False,
            event_count=count,
            head_hash=head_hash,
            signature_mode=self.signature_mode,
            broken_at_seq=seq,
            detail=detail,
        )
