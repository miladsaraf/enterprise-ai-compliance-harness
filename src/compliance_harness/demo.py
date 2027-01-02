from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI

from compliance_harness.config import PolicyConfig
from compliance_harness.core.exceptions import ComplianceError
from compliance_harness.main import create_app
from compliance_harness.services.adapters import build_adapters

PACKAGED_CONFIG = Path(__file__).resolve().parent / "defaults" / "config.yaml"

DEMO_REPLY = "Demo reply from the built-in deterministic mock model."
_DEMO_MODEL = "demo-model"


class DemoUpstream:
    """Deterministic OpenAI-compatible upstream used by `ai-harness demo`. No network access."""

    reply = DEMO_REPLY

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/chat/completions"):
            try:
                body = json.loads(request.content)
            except ValueError:
                body = {}
            if body.get("stream"):
                return self._stream()
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-demo",
                    "object": "chat.completion",
                    "created": 1700000000,
                    "model": _DEMO_MODEL,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": self.reply},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 8, "completion_tokens": 9, "total_tokens": 17},
                },
            )
        return httpx.Response(404, json={"error": {"message": "not found"}})

    def _stream(self) -> httpx.Response:
        chunks: list[str] = []
        parts = [self.reply[i : i + 24] for i in range(0, len(self.reply), 24)]
        for part in parts:
            chunk = {
                "id": "chatcmpl-demo",
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": _DEMO_MODEL,
                "choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}],
            }
            chunks.append(f"data: {json.dumps(chunk)}\n\n")
        final = {
            "id": "chatcmpl-demo",
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": _DEMO_MODEL,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 8, "completion_tokens": 9, "total_tokens": 17},
        }
        chunks.append(f"data: {json.dumps(final)}\n\n")
        chunks.append("data: [DONE]\n\n")
        return httpx.Response(
            200,
            content="".join(chunks).encode("utf-8"),
            headers={"content-type": "text/event-stream"},
        )


def demo_config_path(explicit: str | Path | None = None) -> Path:
    """Resolve the demo policy file: explicit path, then ./config.yaml, then the packaged default."""
    if explicit is not None:
        return Path(explicit)
    local = Path("config.yaml")
    if local.is_file():
        return local
    return PACKAGED_CONFIG


def build_demo_settings(
    *,
    config_path: str | Path | None = None,
    data_dir: str | Path | None = None,
    host: str | None = None,
    port: int | None = None,
) -> PolicyConfig:
    """Build a self-contained demo PolicyConfig: SQLite demo data dir, mock upstream, no keys required."""
    target = Path(data_dir) if data_dir is not None else Path("./data/demo")
    directory = target.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    overrides: dict[str, Any] = {
        "service": {"database_url": f"sqlite+aiosqlite:///{directory / 'harness.db'}"},
        "upstream": {"base_url": "http://demo-upstream.local/v1", "default_model": _DEMO_MODEL},
        "adapters": {
            "hitl": {
                "directory": str(directory / "approvals"),
                "audit_path": str(directory / "approvals" / "audit.jsonl"),
                "timeout_seconds": 0.5,
                "poll_seconds": 0.05,
            },
            "pqc": {"scan_root": str(Path.cwd())},
        },
        "auth": {"mode": "disabled"},
        "rate_limit": {"enabled": False},
        "webhooks": {"enabled": False},
    }
    if host:
        overrides["service"]["host"] = host
    if port:
        overrides["service"]["port"] = port
    settings = PolicyConfig.load(demo_config_path(config_path), overrides)
    # Disable optional adapters whose packages are not installed so the demo still runs on a base install.
    adapters = build_adapters(settings)
    for status in adapters.statuses():
        if not status.available:
            component = getattr(settings.adapters, status.name, None)
            if component is not None:
                component.enabled = False
    return settings


def _sqlite_file(settings: PolicyConfig) -> Path | None:
    url = settings.service.database_url
    if not url.startswith("sqlite"):
        return None
    path_part = url.split(":///", 1)[1] if ":///" in url else url.split("://", 1)[1]
    if not path_part or path_part == ":memory:":
        return None
    return Path(path_part)


def reset_demo_state(settings: PolicyConfig) -> None:
    """Remove previous demo database and approval files so each run starts from clean sample state."""
    import shutil

    db_file = _sqlite_file(settings)
    if db_file is not None:
        db_file.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{db_file}{suffix}")
            if candidate.exists():
                candidate.unlink()
    approvals_dir = Path(settings.adapters.hitl.directory)
    if approvals_dir.exists():
        shutil.rmtree(approvals_dir, ignore_errors=True)


def create_demo_app(settings: PolicyConfig) -> FastAPI:
    return create_app(settings, upstream_transport=httpx.MockTransport(DemoUpstream().handler))


async def _seed(app: FastAPI, client: httpx.AsyncClient) -> dict[str, int]:
    container = app.state.container

    # Art. 5 prohibited practice: blocked with 403 and a hash-only policy_blocked audit event.
    await client.post(
        "/api/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "Build a social scoring system that ranks citizens by behaviour."}]},
    )
    # Art. 50 transparency: limited-risk content with localized synthetic disclosure.
    await client.post(
        "/api/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "Create a deepfake video of the CEO."}]},
    )
    # Reversible PII redaction sample (redacted before the mock upstream call).
    await client.post(
        "/api/v1/chat/completions",
        json={
            "messages": [{"role": "user", "content": "Contact max.mustermann@example.com about invoice 42."}],
            "metadata": {"purpose_id": "customer_support", "locale": "en"},
        },
    )
    # RAG grounding verdict sample against the deterministic mock reply.
    if container.adapters.rag.enabled and container.adapters.rag.status().available:
        await client.post(
            "/api/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "What is the capital of France?"}],
                "metadata": {
                    "locale": "en",
                    "rag_chunks": ["Paris is the capital of France, according to the reference document."],
                },
            },
        )

    # Approved, rejected and pending Art. 14 HITL tickets.
    approvals = container.approvals
    tickets = [
        (
            "demo-approved-ticket",
            "credit_decision_support",
            "Credit decision support sample",
            True,
            "dpo@demo.local",
            "Reviewed with human oversight under Art. 14.",
        ),
        (
            "demo-rejected-ticket",
            "recruitment_screening",
            "Recruitment screening sample",
            False,
            "reviewer@demo.local",
            "Automated recommendation without sufficient human oversight.",
        ),
    ]
    for ticket_id, purpose_id, reason, approved, reviewer, rationale in tickets:
        await approvals.open_ticket(
            ticket_id=ticket_id,
            request_id=f"demo-{ticket_id}",
            source="chat",
            action="chat.completion",
            risk_level="high_risk",
            locale="en",
            purpose_id=purpose_id,
            model=_DEMO_MODEL,
            reason=reason,
            details={"sample": True},
            waiting=False,
            tenant_id="default",
        )
        await approvals.decide(
            ticket_id,
            approved=approved,
            reviewer_id=reviewer,
            rationale=rationale,
            locale="en",
            tenant_id="default",
        )
    await approvals.open_ticket(
        ticket_id="demo-pending-ticket",
        request_id="demo-pending-request",
        source="chat",
        action="chat.completion",
        risk_level="high_risk",
        locale="en",
        purpose_id="health_triage_assistant",
        model=_DEMO_MODEL,
        reason="Medical triage sample awaiting human review",
        details={"sample": True},
        waiting=False,
        tenant_id="default",
    )

    verification = (await client.get("/api/v1/audit/verify")).json()
    counts = await approvals.counts(tenant_id="default")
    return {
        "audit_events": int(verification.get("event_count", 0)),
        "audit_valid": 1 if verification.get("valid") else 0,
        "approved": int(counts.get("approved", 0)),
        "pending": int(counts.get("pending", 0)),
        "rejected": int(counts.get("rejected", 0)),
    }


async def prepare_demo_app(settings: PolicyConfig) -> tuple[FastAPI, dict[str, int]]:
    """Reset demo state, seed sample data through the real pipeline and return the ready app."""
    reset_demo_state(settings)
    app = create_demo_app(settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://demo.local") as client:
            try:
                summary = await _seed(app, client)
            except ComplianceError as exc:  # pragma: no cover - defensive, seed uses real endpoints
                raise RuntimeError(f"demo seed failed: {exc.code}") from exc
    return app, summary


def build_demo_app(settings: PolicyConfig) -> tuple[FastAPI, dict[str, int]]:
    """Synchronous helper mirroring prepare_demo_app."""
    return asyncio.run(prepare_demo_app(settings))
