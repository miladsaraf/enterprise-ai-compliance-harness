from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import httpx

from compliance_harness.core.models import ChatMessage


class GatewayError(Exception):
    """Raised when the harness returns an error response (including 202 approval pending)."""

    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self.payload = payload
        error = payload.get("error") if isinstance(payload, dict) else None
        message = error.get("message") if isinstance(error, dict) else None
        super().__init__(message or f"gateway returned HTTP {status_code}")


class ComplianceGateway:
    """Python SDK client for the Enterprise AI Compliance Harness."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        *,
        api_key: str | None = None,
        timeout: float = 60.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        headers = {"accept": "application/json"}
        if api_key:
            headers["authorization"] = f"Bearer {api_key}"
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=timeout, headers=headers)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = self._client.request(method, f"{self.base_url}{path}", **kwargs)
        if response.status_code >= 400:
            try:
                payload = response.json()
            except ValueError:
                payload = {"error": {"message": response.text, "type": "http_error", "code": "http_error"}}
            raise GatewayError(response.status_code, payload)
        return response.json()

    def chat(
        self,
        messages: Sequence[Mapping[str, Any] | ChatMessage],
        *,
        model: str | None = None,
        purpose_id: str | None = None,
        locale: str | None = None,
        rag_chunks: Sequence[str] | None = None,
        require_approval: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "messages": [message.model_dump() if isinstance(message, ChatMessage) else dict(message) for message in messages],
            "stream": False,
        }
        if model:
            payload["model"] = model
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        metadata: dict[str, Any] = {}
        if purpose_id:
            metadata["purpose_id"] = purpose_id
        if locale:
            metadata["locale"] = locale
        if rag_chunks is not None:
            metadata["rag_chunks"] = list(rag_chunks)
        if require_approval:
            metadata["require_approval"] = True
        if metadata:
            payload["metadata"] = metadata
        return self._request("POST", "/api/v1/chat/completions", json=payload)

    def verify_audit(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/audit/verify")

    def purposes(self, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return self._request("GET", "/api/v1/register/purposes", params=params)

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/health")

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "ComplianceGateway":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
