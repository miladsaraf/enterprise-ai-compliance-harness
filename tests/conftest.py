from __future__ import annotations

import copy
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from compliance_harness.config import PolicyConfig
from compliance_harness.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config.yaml"


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def test_overrides(tmp_path: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    overrides: dict[str, Any] = {
        "service": {"database_url": f"sqlite+aiosqlite:///{tmp_path / 'harness.db'}"},
        "upstream": {"base_url": "http://upstream.test/v1", "default_model": "test-model"},
        "adapters": {
            "hitl": {
                "directory": str(tmp_path / "approvals"),
                "audit_path": str(tmp_path / "approvals" / "audit.jsonl"),
                "timeout_seconds": 0.15,
                "poll_seconds": 0.02,
            },
            "pqc": {"scan_root": str(tmp_path)},
        },
    }
    if extra:
        overrides = deep_merge(overrides, extra)
    return overrides


def make_settings(tmp_path: Path, extra: dict[str, Any] | None = None) -> PolicyConfig:
    return PolicyConfig.load(CONFIG_PATH, test_overrides(tmp_path, extra))


def write_config(tmp_path: Path, extra: dict[str, Any] | None = None) -> Path:
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    merged = deep_merge(data, test_overrides(tmp_path, extra))
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


class FakeUpstream:
    """In-process OpenAI-compatible upstream served through an httpx MockTransport."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.reply = "Standardantwort des Modells."
        self.stream_chunks: list[str] | None = None
        self.status_code = 200
        self.model = "test-model"

    def _stream_response(self) -> httpx.Response:
        chunks = self.stream_chunks if self.stream_chunks is not None else [self.reply]
        lines: list[str] = []
        for text in chunks:
            chunk = {
                "id": "chatcmpl-upstream",
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": self.model,
                "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
            }
            lines.append(f"data: {json.dumps(chunk)}\n\n")
        final = {
            "id": "chatcmpl-upstream",
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": self.model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12},
        }
        lines.append(f"data: {json.dumps(final)}\n\n")
        lines.append("data: [DONE]\n\n")
        return httpx.Response(
            200,
            content="".join(lines).encode("utf-8"),
            headers={"content-type": "text/event-stream"},
        )

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/chat/completions"):
            body = json.loads(request.content)
            self.requests.append(body)
            if self.status_code >= 400:
                return httpx.Response(self.status_code, json={"error": {"message": "upstream down"}})
            if body.get("stream"):
                return self._stream_response()
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-upstream",
                    "object": "chat.completion",
                    "created": 1700000000,
                    "model": self.model,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": self.reply},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12},
                },
            )
        return httpx.Response(404, json={"error": {"message": "not found"}})


class Harness:
    def __init__(self, app: Any, client: httpx.AsyncClient, upstream: FakeUpstream, settings: PolicyConfig) -> None:
        self.app = app
        self.client = client
        self.upstream = upstream
        self.settings = settings
        self.container = app.state.container

    async def chat(self, content: str = "Hello", **extra: Any) -> httpx.Response:
        payload: dict[str, Any] = {"messages": [{"role": "user", "content": content}], "stream": False}
        payload.update(extra)
        return await self.client.post("/api/v1/chat/completions", json=payload)


@pytest.fixture
async def harness(tmp_path: Path):
    settings = make_settings(tmp_path)
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            yield Harness(app, client, upstream, settings)


@asynccontextmanager
async def running_harness(
    settings: PolicyConfig, upstream: FakeUpstream | None = None
) -> AsyncIterator[Harness]:
    """Start an app with a specific PolicyConfig and yield a Harness bound to an ASGI client."""
    fake = upstream or FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(fake.handler))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            yield Harness(app, client, fake, settings)


@pytest.fixture
async def approval_harness(tmp_path: Path):
    settings = make_settings(
        tmp_path,
        {
            "adapters": {
                "hitl": {
                    "timeout_seconds": 3.0,
                    "poll_seconds": 0.02,
                }
            }
        },
    )
    upstream = FakeUpstream()
    app = create_app(settings, upstream_transport=httpx.MockTransport(upstream.handler))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://harness.test") as client:
            yield Harness(app, client, upstream, settings)
