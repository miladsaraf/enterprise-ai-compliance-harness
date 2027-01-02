from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from compliance_harness.config import PolicyConfig, RateLimitConfig
from compliance_harness.main import create_app
from compliance_harness.services.security import (
    RedisTokenBucketRateLimiter,
    TokenBucketRateLimiter,
    build_rate_limiter,
)
from tests.conftest import make_settings, running_harness


class FakeRedis:
    """Minimal synchronous Redis stand-in shared by multiple limiter instances."""

    def __init__(self) -> None:
        self.hashes: dict[str, dict[str, str]] = {}
        self.now = 1000.0
        self.eval_calls = 0

    def eval(self, script: str, numkeys: int, key: str, rate: Any, burst: Any) -> list[Any]:
        assert numkeys == 1
        assert "redis.call('TIME')" in script
        self.eval_calls += 1
        rate_f = float(rate)
        burst_f = float(burst)
        entry = self.hashes.get(key)
        if entry is None:
            tokens = burst_f
            ts = self.now
        else:
            tokens = float(entry["tokens"])
            ts = float(entry["ts"])
        elapsed = max(0.0, self.now - ts)
        tokens = min(burst_f, tokens + elapsed * rate_f)
        if tokens >= 1.0:
            tokens -= 1.0
            allowed = 1
            retry = 0.0
        else:
            allowed = 0
            retry = (1.0 - tokens) / rate_f
        self.hashes[key] = {"tokens": str(tokens), "ts": str(self.now)}
        return [allowed, str(retry)]

    def scan_iter(self, match: str) -> list[str]:
        prefix = match.rstrip("*")
        return [key for key in self.hashes if key.startswith(prefix)]

    def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if self.hashes.pop(key, None) is not None:
                removed += 1
        return removed


def test_two_limiter_instances_share_one_tenant_quota() -> None:
    store = FakeRedis()
    replica_a = RedisTokenBucketRateLimiter(requests_per_minute=60, burst=2, client=store, key_prefix="aih:test:")
    replica_b = RedisTokenBucketRateLimiter(requests_per_minute=60, burst=2, client=store, key_prefix="aih:test:")

    assert replica_a.consume("acme")[0] is True
    assert replica_b.consume("acme")[0] is True
    allowed, retry_after = replica_a.consume("acme")
    assert allowed is False
    assert retry_after > 0
    # Another tenant has an independent bucket on the same shared store.
    assert replica_b.consume("globex")[0] is True
    assert store.eval_calls == 4


def test_redis_limiter_refills_over_time() -> None:
    store = FakeRedis()
    limiter = RedisTokenBucketRateLimiter(requests_per_minute=60, burst=1, client=store)
    assert limiter.consume("acme")[0] is True
    assert limiter.consume("acme")[0] is False
    store.now += 1.0  # one token per second at 60 requests/minute
    assert limiter.consume("acme")[0] is True


async def test_two_apps_sharing_redis_limiter_enforce_one_quota(tmp_path: Path) -> None:
    store = FakeRedis()
    first = RedisTokenBucketRateLimiter(requests_per_minute=60, burst=2, client=store)
    second = RedisTokenBucketRateLimiter(requests_per_minute=60, burst=2, client=store)
    import httpx

    app_one = create_app(
        make_settings(tmp_path, {"rate_limit": {"enabled": True, "backend": "memory"}}),
        rate_limiter=first,
    )
    app_two = create_app(
        make_settings(tmp_path, {"rate_limit": {"enabled": True, "backend": "memory"}}),
        rate_limiter=second,
    )

    async with (
        app_one.router.lifespan_context(app_one),
        app_two.router.lifespan_context(app_two),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app_one), base_url="http://one.test") as client_one,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app_two), base_url="http://two.test") as client_two,
    ):
        first_response = await client_one.get("/api/v1/register/purposes")
        second_response = await client_two.get("/api/v1/register/purposes")
        third_response = await client_one.get("/api/v1/register/purposes")
        fourth_response = await client_two.get("/api/v1/register/purposes")
    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert third_response.status_code == 429
    assert fourth_response.status_code == 429


def test_build_rate_limiter_defaults_to_memory() -> None:
    limiter = build_rate_limiter(RateLimitConfig(requests_per_minute=60, burst=2))
    assert isinstance(limiter, TokenBucketRateLimiter)


def test_rate_limit_config_validates_backend_and_redis_url() -> None:
    config = RateLimitConfig(backend="redis", redis_url="redis://cache.internal:6379/1")
    assert config.backend == "redis"
    with pytest.raises(ValidationError):
        RateLimitConfig(backend="redis", redis_url="http://not-redis")
    with pytest.raises(ValidationError):
        RateLimitConfig(backend="memcached")  # type: ignore[arg-type]


def test_config_yaml_accepts_redis_backend(tmp_path: Path) -> None:
    settings = PolicyConfig.load(
        Path(__file__).resolve().parents[1] / "config.yaml",
        {
            "service": {"database_url": f"sqlite+aiosqlite:///{tmp_path / 'x.db'}"},
            "rate_limit": {"backend": "redis", "redis_url": "redis://localhost:6379/0"},
        },
    )
    assert settings.rate_limit.backend == "redis"
    assert settings.rate_limit.redis_key_prefix == "aih:ratelimit:"


@pytest.mark.skipif(
    not os.environ.get("AIH_TEST_REDIS_URL"),
    reason="set AIH_TEST_REDIS_URL to run against a real Redis server",
)
def test_real_redis_backend_when_available() -> None:
    import redis

    client = redis.Redis.from_url(os.environ["AIH_TEST_REDIS_URL"], decode_responses=True)
    prefix = "aih:test:real:"
    limiter_a = RedisTokenBucketRateLimiter(
        requests_per_minute=60, burst=2, client=client, key_prefix=prefix
    )
    limiter_b = RedisTokenBucketRateLimiter(
        requests_per_minute=60, burst=2, client=client, key_prefix=prefix
    )
    limiter_a.reset()
    try:
        assert limiter_a.consume("tenant-real")[0] is True
        assert limiter_b.consume("tenant-real")[0] is True
        assert limiter_a.consume("tenant-real")[0] is False
    finally:
        limiter_a.reset()


async def test_default_harness_still_rate_limits_with_memory(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, {"rate_limit": {"requests_per_minute": 60, "burst": 1}})
    async with running_harness(settings) as harness:
        assert (await harness.client.get("/api/v1/register/purposes")).status_code == 200
        assert (await harness.client.get("/api/v1/register/purposes")).status_code == 429
