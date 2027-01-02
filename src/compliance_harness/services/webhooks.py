from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog

from compliance_harness.config import WebhookConfig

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


class WebhookDispatcher:
    """Asynchronous, non-blocking HMAC-SHA256-signed alert webhooks for compliance events."""

    def __init__(
        self,
        config: WebhookConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        secret: str | None = None,
    ) -> None:
        self._config = config
        self._secret_override = secret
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

    async def _deliver(self, event: str, data: dict[str, Any]) -> None:
        timestamp = str(int(time.time()))
        payload = {
            "event": event,
            "sent_at": datetime.now(UTC).isoformat(),
            "data": data,
        }
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {
            "content-type": "application/json",
            "user-agent": "enterprise-ai-compliance-harness-webhook/1.0",
            "x-harness-event": event,
            "x-harness-timestamp": timestamp,
        }
        secret = self.secret
        if secret:
            headers["x-harness-signature"] = sign_webhook_payload(secret, timestamp, body)
        for url in self._config.urls:
            for attempt in range(self._config.max_retries + 1):
                try:
                    response = await self._client.post(url, content=body, headers=headers)
                except httpx.HTTPError as exc:
                    _logger.warning(
                        "webhook_delivery_failed",
                        webhook_event=event,
                        attempt=attempt + 1,
                        error_type=type(exc).__name__,
                    )
                else:
                    if response.status_code < 400:
                        _logger.info("webhook_delivered", webhook_event=event, status=response.status_code)
                        break
                    _logger.warning(
                        "webhook_delivery_rejected",
                        webhook_event=event,
                        attempt=attempt + 1,
                        status=response.status_code,
                    )
                if attempt < self._config.max_retries:
                    await asyncio.sleep(0.05 * (attempt + 1))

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
