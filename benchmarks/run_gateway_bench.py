#!/usr/bin/env python3
"""Deterministic in-process gateway benchmark.

Measures latency percentiles and throughput for:
  1. baseline_pass_through - minimal OpenAI-compatible client call against the mock upstream (no compliance pipeline)
  2. full_compliance        - POST /api/v1/chat/completions through the complete pipeline (classifier, PII shield, audit, ...)
  3. streaming              - POST /api/v1/chat/completions with stream=true (full SSE consumption)

The upstream is a local deterministic mock served through an httpx MockTransport.
The harness runs in-process through httpx ASGITransport, so the numbers show
framework and pipeline overhead without network or uvicorn worker effects.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import platform
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from compliance_harness.config import PolicyConfig
from compliance_harness.main import create_app
from compliance_harness.services.router import UpstreamClient
from compliance_harness.telemetry.audit import configure_logging

REPLY_TEXT = "Benchmark reply for the compliance gateway."
UPSTREAM_MODEL = "bench-model"


def upstream_handler(request: httpx.Request) -> httpx.Response:
    if request.method == "POST" and request.url.path.endswith("/chat/completions"):
        body = json.loads(request.content)
        if body.get("stream"):
            head = {
                "id": "chatcmpl-bench",
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": UPSTREAM_MODEL,
                "choices": [{"index": 0, "delta": {"content": REPLY_TEXT}, "finish_reason": None}],
            }
            tail = {
                "id": "chatcmpl-bench",
                "object": "chat.completion.chunk",
                "created": 1700000000,
                "model": UPSTREAM_MODEL,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 8, "completion_tokens": 6, "total_tokens": 14},
            }
            content = f"data: {json.dumps(head)}\n\ndata: {json.dumps(tail)}\n\ndata: [DONE]\n\n"
            return httpx.Response(200, content=content.encode(), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-bench",
                "object": "chat.completion",
                "created": 1700000000,
                "model": UPSTREAM_MODEL,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": REPLY_TEXT},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 8, "completion_tokens": 6, "total_tokens": 14},
            },
        )
    return httpx.Response(404, json={"error": {"message": "not found"}})


def settings_for(tmp: Path) -> PolicyConfig:
    overrides: dict[str, Any] = {
        "service": {"database_url": f"sqlite+aiosqlite:///{tmp / 'bench.db'}"},
        "upstream": {"base_url": "http://upstream.bench/v1", "default_model": UPSTREAM_MODEL, "timeout_seconds": 30.0},
        "adapters": {
            "hitl": {
                "directory": str(tmp / "approvals"),
                "audit_path": str(tmp / "approvals" / "audit.jsonl"),
                "timeout_seconds": 0.1,
                "poll_seconds": 0.02,
            },
            "pqc": {"scan_root": str(tmp)},
        },
        "audit": {"enabled": True, "store_content": False},
        "rate_limit": {"enabled": False},
    }
    return PolicyConfig.load(REPO_ROOT / "config.yaml", overrides)


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, min(len(sorted_values) - 1, round((pct / 100.0) * (len(sorted_values) - 1))))
    return sorted_values[index]


async def measure(iterations: int, call: Any) -> dict[str, float]:
    durations: list[float] = []
    total_start = time.perf_counter()
    for _ in range(iterations):
        start = time.perf_counter()
        await call()
        durations.append(time.perf_counter() - start)
    total = time.perf_counter() - total_start
    durations.sort()
    return {
        "iterations": iterations,
        "total_seconds": round(total, 4),
        "mean_ms": round((sum(durations) / len(durations)) * 1000, 3),
        "p50_ms": round(percentile(durations, 50) * 1000, 3),
        "p95_ms": round(percentile(durations, 95) * 1000, 3),
        "p99_ms": round(percentile(durations, 99) * 1000, 3),
        "min_ms": round(durations[0] * 1000, 3),
        "max_ms": round(durations[-1] * 1000, 3),
        "requests_per_second": round(iterations / total, 2),
    }


async def run(args: argparse.Namespace) -> dict[str, Any]:
    configure_logging("ERROR")
    with tempfile.TemporaryDirectory(prefix="aih-bench-") as tmp_name:
        tmp = Path(tmp_name)
        settings = settings_for(tmp)
        transport = httpx.MockTransport(upstream_handler)
        app = create_app(settings, upstream_transport=transport)
        configure_logging("CRITICAL")
        import logging

        logging.getLogger("httpx").setLevel(logging.ERROR)
        payload_text = "Please summarise this quarterly logistics note for the internal team."
        request_body: dict[str, Any] = {
            "messages": [{"role": "user", "content": payload_text}],
            "stream": False,
            "metadata": {"locale": "en", "purpose_id": "internal_knowledge_assistant"},
        }
        stream_body = {**request_body, "stream": True}

        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://bench.local"
        ) as client:
            upstream = UpstreamClient(
                base_url="http://upstream.bench/v1",
                api_key=None,
                timeout_seconds=30.0,
                transport=transport,
            )

            async def baseline() -> None:
                result = await upstream.chat(
                    {"model": UPSTREAM_MODEL, "messages": [{"role": "user", "content": payload_text}], "stream": False}
                )
                if not result.content:
                    raise RuntimeError("empty baseline response")

            async def compliance() -> None:
                response = await client.post("/api/v1/chat/completions", json=request_body)
                if response.status_code != 200:
                    raise RuntimeError(f"compliance request failed: HTTP {response.status_code}: {response.text}")

            async def streaming() -> None:
                response = await client.post("/api/v1/chat/completions", json=stream_body)
                if response.status_code != 200 or "text/event-stream" not in response.headers.get("content-type", ""):
                    raise RuntimeError(f"streaming request failed: HTTP {response.status_code}")
                if "data: [DONE]" not in response.text:
                    raise RuntimeError("stream did not finish with [DONE]")

            for _ in range(args.warmup):
                await baseline()
                await compliance()
                await streaming()

            healthy = await client.get("/api/v1/health")
            if healthy.status_code != 200:
                raise RuntimeError("health endpoint is not ready")

            results = {
                "baseline_pass_through": await measure(args.iterations, baseline),
                "full_compliance": await measure(args.iterations, compliance),
                "streaming": await measure(args.iterations, streaming),
            }
            await upstream.aclose()

        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "context": {
                "python": sys.version.split()[0],
                "implementation": platform.python_implementation(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor() or "unknown",
                "cpu_count": __import__("os").cpu_count(),
                "iterations": args.iterations,
                "warmup": args.warmup,
                "mode": "in-process ASGITransport + httpx MockTransport upstream; single client, sequential requests",
                "policy_hash": settings.policy_hash,
            },
            "results": results,
        }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "| Mode | Iterations | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Requests/s |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, metrics in report["results"].items():
        lines.append(
            f"| `{name}` | {metrics['iterations']} | {metrics['mean_ms']} | {metrics['p50_ms']} | "
            f"{metrics['p95_ms']} | {metrics['p99_ms']} | {metrics['requests_per_second']} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=150, help="Measured requests per mode (default: 150).")
    parser.add_argument("--warmup", type=int, default=20, help="Warmup requests per mode (default: 20).")
    parser.add_argument("--json", type=Path, default=None, help="Write the full JSON report to this path.")
    args = parser.parse_args()
    if args.iterations < 10:
        parser.error("--iterations must be at least 10")

    report = asyncio.run(run(args))
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["context"], indent=2, ensure_ascii=False))
    print()
    print(render_markdown(report))


if __name__ == "__main__":
    main()
