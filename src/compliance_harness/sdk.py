from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from typing import Any, Self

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


def _chat_payload(
    messages: Sequence[Mapping[str, Any] | ChatMessage],
    *,
    stream: bool,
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
        "stream": stream,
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
    return payload


def _error_payload(response: httpx.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        payload = {"error": {"message": response.text, "type": "http_error", "code": "http_error"}}
    return payload if isinstance(payload, dict) else {"error": {"message": str(payload), "type": "http_error", "code": "http_error"}}


def _parse_sse_line(line: str) -> dict[str, Any] | None:
    """Parse one SSE line. Returns None for comments, blank lines and the [DONE] marker."""
    stripped = line.strip()
    if not stripped or not stripped.startswith("data:"):
        return None
    data = stripped[len("data:") :].strip()
    if not data or data == "[DONE]":
        return None
    chunk = json.loads(data)
    return chunk if isinstance(chunk, dict) else None


def _simulate_payload(
    prompt: str | None,
    *,
    purpose_id: str | None,
    locale: str | None,
    risk_tier: str | None,
    rag_chunks: Sequence[str] | None,
    require_approval: bool,
    tool: str | None,
    arguments: dict[str, Any] | None,
    record_audit: bool,
    tenant_id: str | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "prompt": prompt or "",
        "require_approval": require_approval,
        "record_audit": record_audit,
    }
    if purpose_id:
        payload["purpose_id"] = purpose_id
    if locale:
        payload["locale"] = locale
    if risk_tier:
        payload["risk_tier"] = risk_tier
    if rag_chunks is not None:
        payload["rag_chunks"] = list(rag_chunks)
    if tool:
        payload["tool"] = tool
    if arguments is not None:
        payload["arguments"] = dict(arguments)
    if tenant_id:
        payload["tenant_id"] = tenant_id
    return payload


class ComplianceGateway:
    """Synchronous Python SDK client for the Enterprise AI Compliance Harness."""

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
            raise GatewayError(response.status_code, _error_payload(response))
        return response.json()

    def _request_bytes(self, method: str, path: str, **kwargs: Any) -> bytes:
        response = self._client.request(method, f"{self.base_url}{path}", **kwargs)
        if response.status_code >= 400:
            raise GatewayError(response.status_code, _error_payload(response))
        return response.content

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
        payload = _chat_payload(
            messages,
            stream=False,
            model=model,
            purpose_id=purpose_id,
            locale=locale,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return self._request("POST", "/api/v1/chat/completions", json=payload)

    def chat_stream(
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
    ) -> Iterator[dict[str, Any]]:
        """Yield parsed OpenAI-compatible SSE chunks, including the final chunk with compliance data."""
        payload = _chat_payload(
            messages,
            stream=True,
            model=model,
            purpose_id=purpose_id,
            locale=locale,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        with self._client.stream("POST", f"{self.base_url}/api/v1/chat/completions", json=payload) as response:
            if response.status_code >= 400:
                response.read()
                raise GatewayError(response.status_code, _error_payload(response))
            for line in response.iter_lines():
                chunk = _parse_sse_line(line)
                if chunk is not None:
                    yield chunk

    def simulate_policy(
        self,
        prompt: str | None = None,
        *,
        purpose_id: str | None = None,
        locale: str | None = None,
        risk_tier: str | None = None,
        rag_chunks: Sequence[str] | None = None,
        require_approval: bool = False,
        tool: str | None = None,
        arguments: dict[str, Any] | None = None,
        record_audit: bool = False,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        payload = _simulate_payload(
            prompt,
            purpose_id=purpose_id,
            locale=locale,
            risk_tier=risk_tier,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            tool=tool,
            arguments=arguments,
            record_audit=record_audit,
            tenant_id=tenant_id,
        )
        return self._request("POST", "/api/v1/policy/simulate", json=payload)

    def list_approvals(
        self,
        *,
        status: str | None = None,
        risk_level: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status
        if risk_level:
            params["risk_level"] = risk_level
        return self._request("GET", "/api/v1/approvals", params=params)

    def get_approval(self, ticket_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/approvals/{ticket_id}")

    def approve(
        self, ticket_id: str, *, reviewer_id: str, rationale: str | None = None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"reviewer_id": reviewer_id}
        if rationale is not None:
            payload["rationale"] = rationale
        return self._request("POST", f"/api/v1/approvals/{ticket_id}/approve", json=payload)

    def reject(self, ticket_id: str, *, reviewer_id: str, rationale: str) -> dict[str, Any]:
        payload = {"reviewer_id": reviewer_id, "rationale": rationale}
        return self._request("POST", f"/api/v1/approvals/{ticket_id}/reject", json=payload)

    def evaluate_tool(
        self,
        tool: str,
        arguments: dict[str, Any] | None = None,
        *,
        agent_role: str | None = None,
        risk_tier: str | None = None,
        locale: str | None = None,
        purpose_id: str | None = None,
        require_approval: bool = False,
        reason: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "tool": tool,
            "arguments": dict(arguments or {}),
            "require_approval": require_approval,
        }
        if agent_role:
            payload["agent_role"] = agent_role
        if risk_tier:
            payload["risk_tier"] = risk_tier
        if locale:
            payload["locale"] = locale
        if purpose_id:
            payload["purpose_id"] = purpose_id
        if reason:
            payload["reason"] = reason
        return self._request("POST", "/api/v1/tools/evaluate", json=payload)

    def verify_audit(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/audit/verify")

    def audit_checkpoint(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/audit/checkpoint")

    def purposes(self, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return self._request("GET", "/api/v1/register/purposes", params=params)

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/health")

    def inventory_report(self, *, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return self._request("GET", "/api/v1/reports/inventory", params=params)

    def ropa_report(self, *, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return self._request("GET", "/api/v1/reports/ropa", params=params)

    def download_evidence_bundle(self, *, locale: str | None = None) -> bytes:
        params = {"locale": locale} if locale else None
        return self._request_bytes("GET", "/api/v1/reports/bundle", params=params)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


class AsyncComplianceGateway:
    """Asynchronous Python SDK client with the same surface as ComplianceGateway."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        *,
        api_key: str | None = None,
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        headers = {"accept": "application/json"}
        if api_key:
            headers["authorization"] = f"Bearer {api_key}"
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout, headers=headers)

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = await self._client.request(method, f"{self.base_url}{path}", **kwargs)
        if response.status_code >= 400:
            raise GatewayError(response.status_code, _error_payload(response))
        return response.json()

    async def _request_bytes(self, method: str, path: str, **kwargs: Any) -> bytes:
        response = await self._client.request(method, f"{self.base_url}{path}", **kwargs)
        if response.status_code >= 400:
            raise GatewayError(response.status_code, _error_payload(response))
        return response.content

    async def chat(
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
        payload = _chat_payload(
            messages,
            stream=False,
            model=model,
            purpose_id=purpose_id,
            locale=locale,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return await self._request("POST", "/api/v1/chat/completions", json=payload)

    async def chat_stream(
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
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield parsed OpenAI-compatible SSE chunks, including the final chunk with compliance data."""
        payload = _chat_payload(
            messages,
            stream=True,
            model=model,
            purpose_id=purpose_id,
            locale=locale,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        async with self._client.stream("POST", f"{self.base_url}/api/v1/chat/completions", json=payload) as response:
            if response.status_code >= 400:
                await response.aread()
                raise GatewayError(response.status_code, _error_payload(response))
            async for line in response.aiter_lines():
                chunk = _parse_sse_line(line)
                if chunk is not None:
                    yield chunk

    async def simulate_policy(
        self,
        prompt: str | None = None,
        *,
        purpose_id: str | None = None,
        locale: str | None = None,
        risk_tier: str | None = None,
        rag_chunks: Sequence[str] | None = None,
        require_approval: bool = False,
        tool: str | None = None,
        arguments: dict[str, Any] | None = None,
        record_audit: bool = False,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        payload = _simulate_payload(
            prompt,
            purpose_id=purpose_id,
            locale=locale,
            risk_tier=risk_tier,
            rag_chunks=rag_chunks,
            require_approval=require_approval,
            tool=tool,
            arguments=arguments,
            record_audit=record_audit,
            tenant_id=tenant_id,
        )
        return await self._request("POST", "/api/v1/policy/simulate", json=payload)

    async def list_approvals(
        self,
        *,
        status: str | None = None,
        risk_level: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if status:
            params["status"] = status
        if risk_level:
            params["risk_level"] = risk_level
        return await self._request("GET", "/api/v1/approvals", params=params)

    async def get_approval(self, ticket_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/v1/approvals/{ticket_id}")

    async def approve(
        self, ticket_id: str, *, reviewer_id: str, rationale: str | None = None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"reviewer_id": reviewer_id}
        if rationale is not None:
            payload["rationale"] = rationale
        return await self._request("POST", f"/api/v1/approvals/{ticket_id}/approve", json=payload)

    async def reject(self, ticket_id: str, *, reviewer_id: str, rationale: str) -> dict[str, Any]:
        payload = {"reviewer_id": reviewer_id, "rationale": rationale}
        return await self._request("POST", f"/api/v1/approvals/{ticket_id}/reject", json=payload)

    async def evaluate_tool(
        self,
        tool: str,
        arguments: dict[str, Any] | None = None,
        *,
        agent_role: str | None = None,
        risk_tier: str | None = None,
        locale: str | None = None,
        purpose_id: str | None = None,
        require_approval: bool = False,
        reason: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "tool": tool,
            "arguments": dict(arguments or {}),
            "require_approval": require_approval,
        }
        if agent_role:
            payload["agent_role"] = agent_role
        if risk_tier:
            payload["risk_tier"] = risk_tier
        if locale:
            payload["locale"] = locale
        if purpose_id:
            payload["purpose_id"] = purpose_id
        if reason:
            payload["reason"] = reason
        return await self._request("POST", "/api/v1/tools/evaluate", json=payload)

    async def verify_audit(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/audit/verify")

    async def audit_checkpoint(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/audit/checkpoint")

    async def purposes(self, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return await self._request("GET", "/api/v1/register/purposes", params=params)

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/health")

    async def inventory_report(self, *, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return await self._request("GET", "/api/v1/reports/inventory", params=params)

    async def ropa_report(self, *, locale: str | None = None) -> dict[str, Any]:
        params = {"locale": locale} if locale else None
        return await self._request("GET", "/api/v1/reports/ropa", params=params)

    async def download_evidence_bundle(self, *, locale: str | None = None) -> bytes:
        params = {"locale": locale} if locale else None
        return await self._request_bytes("GET", "/api/v1/reports/bundle", params=params)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def close(self) -> None:
        await self.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()
