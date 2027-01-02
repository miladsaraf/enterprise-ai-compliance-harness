from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from compliance_harness.config import WebhookConfig
from compliance_harness.db.tables import WebhookDelivery
from compliance_harness.telemetry.metrics import HarnessMetrics

_logger = structlog.get_logger("compliance_harness.webhooks")

# Keys that could carry raw prompts, PII or free text are dropped defensively from every webhook payload.
_FORBIDDEN_KEYS = frozenset(
    {
        "prompt",
        "prompt_content",
        "prompt_preview",
        "response_content",
        "messages",
        "content",
        "email",
        "iban",
        "phone",
        "arguments",
        "rationale",
        "comment",
        "reason",
        "subject_id",
    }
)


def sign_webhook_payload(secret: str, timestamp: str, body: bytes) -> str:
    """HMAC-SHA256 signature over '<timestamp>.<body>' formatted as 'sha256=<hex>'."""
    message = timestamp.encode("utf-8") + b"." + body
    digest = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def sanitize_webhook_data(value: Any) -> Any:
    """Recursively remove keys that could hold raw prompts or personal data."""
    if isinstance(value, dict):
        return {
            str(key): sanitize_webhook_data(item)
            for key, item in value.items()
            if str(key).lower() not in _FORBIDDEN_KEYS
        }
    if isinstance(value, list):
        return [sanitize_webhook_data(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


async def list_webhook_deliveries(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    tenant_id: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[WebhookDelivery], int]:
    async with session_factory() as session:
        query = select(WebhookDelivery)
        count_query = select(func.count()).select_from(WebhookDelivery)
        filters = []
        if tenant_id is not None:
            filters.append(WebhookDelivery.tenant_id == tenant_id)
        if status:
            filters.append(WebhookDelivery.status == status)
        for condition in filters:
            query = query.where(condition)
            count_query = count_query.where(condition)
        total = int((await session.execute(count_query)).scalar_one())
        rows = (
            await session.execute(
                query.order_by(WebhookDelivery.created_at.desc(), WebhookDelivery.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
    return list(rows), total


class WebhookDispatcher:
    """Asynchronous, non-blocking HMAC-SHA256-signed alert webhooks for compliance events.

    When a session factory is supplied, every delivery (per URL) is persisted as a metadata-only
    row so failed deliveries survive restarts and can be inspected or retried.
    """

    def __init__(
        self,
        config: WebhookConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        secret: str | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        metrics: HarnessMetrics | None = None,
    ) -> None:
        self._config = config
        self._secret_override = secret
        self._sessions = session_factory
        self._metrics = metrics
        self._client = httpx.AsyncClient(
            timeout=config.timeout_seconds,
            transport=transport,
            follow_redirects=False,
        )
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def enabled(self) -> bool:
        return bool(self._config.enabled and self._config.urls)

    @property
    def secret(self) -> str | None:
        return self._secret_override or self._config.signing_key

    def emit(self, event: str, data: dict[str, Any]) -> bool:
        """Schedule a delivery without blocking the request path. Returns True when scheduled."""
        if not self.enabled or event not in self._config.events:
            return False
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            _logger.warning("webhook_emit_without_running_loop", webhook_event=event)
            return False
        task = loop.create_task(self._deliver(event, sanitize_webhook_data(data)))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return True

    def _headers(self, event: str, timestamp: str, body: bytes) -> dict[str, str]:
        headers = {
            "content-type": "application/json",
            "user-agent": "enterprise-ai-compliance-harness-webhook/1.0",
            "x-harness-event": event,
            "x-harness-timestamp": timestamp,
        }
        secret = self.secret
        if secret:
            headers["x-harness-signature"] = sign_webhook_payload(secret, timestamp, body)
        return headers

    @staticmethod
    def _encode(event: str, data: dict[str, Any]) -> tuple[dict[str, Any], bytes]:
        payload = {
            "event": event,
            "sent_at": datetime.now(UTC).isoformat(),
            "data": data,
        }
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return payload, body

    async def _deliver(self, event: str, data: dict[str, Any]) -> None:
        payload, body = self._encode(event, data)
        tenant_id = str(data.get("tenant_id") or "default") if isinstance(data, dict) else "default"
        for url in self._config.urls:
            row_id = await self._persist_new(tenant_id, event, url, payload)
            await self._attempt(event, tenant_id, url, payload, body, row_id)

    async def _attempt(
        self,
        event: str,
        tenant_id: str,
        url: str,
        payload: dict[str, Any],
        body: bytes,
        row_id: str | None,
    ) -> str:
        """Attempt one URL with bounded retries. Returns the final status."""
        timestamp = str(int(time.time()))
        headers = self._headers(event, timestamp, body)
        attempts = 0
        last_status: int | None = None
        last_error: str | None = None
        delivered = False
        for attempt in range(self._config.max_retries + 1):
            attempts += 1
            try:
                response = await self._client.post(url, content=body, headers=headers)
            except httpx.HTTPError as exc:
                last_status = None
                last_error = type(exc).__name__
                _logger.warning(
                    "webhook_delivery_failed",
                    webhook_event=event,
                    attempt=attempt + 1,
                    error_type=last_error,
                )
                self._metric(event, "failed_attempt")
            else:
                last_status = response.status_code
                if response.status_code < 400:
                    delivered = True
                    last_error = None
                    _logger.info("webhook_delivered", webhook_event=event, status=response.status_code)
                    self._metric(event, "delivered")
                    break
                last_error = f"HTTP {response.status_code}"
                _logger.warning(
                    "webhook_delivery_rejected",
                    webhook_event=event,
                    attempt=attempt + 1,
                    status=response.status_code,
                )
                self._metric(event, "failed_attempt")
            if attempt < self._config.max_retries:
                await asyncio.sleep(0.05 * (attempt + 1))
        status = "delivered" if delivered else "dead_letter"
        if not delivered:
            self._metric(event, "dead_letter")
        await self._persist_result(row_id, status, attempts, last_status, last_error)
        return status

    def _metric(self, event: str, outcome: str) -> None:
        if self._metrics is not None:
            self._metrics.webhook_deliveries.labels(event=event, outcome=outcome).inc()

    async def _persist_new(
        self, tenant_id: str, event: str, url: str, payload: dict[str, Any]
    ) -> str | None:
        if self._sessions is None:
            return None
        row_id = uuid.uuid4().hex
        now = datetime.now(UTC)
        try:
            async with self._sessions() as session:
                session.add(
                    WebhookDelivery(
                        id=row_id,
                        tenant_id=tenant_id,
                        event=event,
                        url=url,
                        payload=payload,
                        status="pending",
                        attempts=0,
                        created_at=now,
                    )
                )
                await session.commit()
        except Exception as exc:  # noqa: BLE001 - persistence must never break delivery
            _logger.warning("webhook_persist_failed", webhook_event=event, error_type=type(exc).__name__)
            return None
        return row_id

    async def _persist_result(
        self,
        row_id: str | None,
        status: str,
        attempts: int,
        last_status: int | None,
        last_error: str | None,
    ) -> None:
        if self._sessions is None or row_id is None:
            return
        try:
            async with self._sessions() as session:
                row = await session.get(WebhookDelivery, row_id)
                if row is None:
                    return
                row.status = status
                row.attempts = attempts
                row.last_status_code = last_status
                row.last_error = last_error[:256] if last_error else None
                row.last_attempt_at = datetime.now(UTC)
                await session.commit()
        except Exception as exc:  # noqa: BLE001 - persistence must never break delivery
            _logger.warning("webhook_persist_failed", error_type=type(exc).__name__)

    async def retry_failed(self, *, tenant_id: str | None = None, limit: int = 100) -> dict[str, int]:
        """Re-deliver dead-letter rows. Returns counts of attempted, delivered and dead-letter outcomes."""
        summary = {"attempted": 0, "delivered": 0, "dead_letter": 0}
        if self._sessions is None:
            return summary
        rows, _total = await list_webhook_deliveries(
            self._sessions, tenant_id=tenant_id, status="dead_letter", limit=limit, offset=0
        )
        for row in rows:
            payload = row.payload if isinstance(row.payload, dict) else {}
            body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            summary["attempted"] += 1
            self._metric(row.event, "retried")
            status = await self._attempt(row.event, row.tenant_id, row.url, payload, body, row.id)
            summary["delivered" if status == "delivered" else "dead_letter"] += 1
        return summary

    async def drain(self) -> None:
        """Wait for all scheduled deliveries (used by tests and graceful shutdown)."""
        pending = list(self._tasks)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    async def aclose(self) -> None:
        await self.client_close()

    async def client_close(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        await self._client.aclose()
