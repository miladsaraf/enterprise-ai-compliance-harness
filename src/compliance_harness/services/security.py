from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from compliance_harness.config import RateLimitConfig
from compliance_harness.core.exceptions import ConfigError
from compliance_harness.db.tables import ApiKey

Role = Literal["admin", "reviewer", "auditor", "client"]
ROLES: tuple[Role, ...] = ("admin", "reviewer", "auditor", "client")

_KEY_PREFIX = "aih_"


def hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str]:
    """Return (raw_key, sha256_hash). Only the hash is persisted."""
    raw = _KEY_PREFIX + secrets.token_urlsafe(32)
    return raw, hash_api_key(raw)


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated caller identity. Carries the tenant scope and RBAC role."""

    tenant_id: str
    role: str
    key_id: str | None = None
    name: str | None = None


class ApiKeyService:
    """API key storage with SHA-256 hashed keys, tenant scope and RBAC role."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = session_factory

    async def create_key(
        self,
        *,
        tenant_id: str,
        role: Role | str,
        name: str,
        created_by: str | None = None,
    ) -> tuple[ApiKey, str]:
        if role not in ROLES:
            raise ValueError(f"unknown role: {role}")
        raw, digest = generate_api_key()
        record = ApiKey(
            id=uuid.uuid4().hex,
            tenant_id=tenant_id,
            name=name,
            role=role,
            key_prefix=raw[:12],
            key_hash=digest,
            created_at=datetime.now(UTC),
            created_by=created_by,
        )
        async with self._sessions() as session:
            session.add(record)
            await session.commit()
        return record, raw

    async def resolve(self, raw: str) -> Principal | None:
        if not raw:
            return None
        digest = hash_api_key(raw)
        async with self._sessions() as session:
            key = (
                await session.execute(
                    select(ApiKey).where(ApiKey.key_hash == digest, ApiKey.revoked_at.is_(None))
                )
            ).scalar_one_or_none()
            # Compare the stored digest in constant time as a second line of defence next to the SQL lookup.
            if key is None or not hmac.compare_digest(key.key_hash, digest):
                return None
            now = datetime.now(UTC)
            last = key.last_used_at
            if last is not None and last.tzinfo is None:
                last = last.replace(tzinfo=UTC)
            if last is None or (now - last).total_seconds() > 30:
                await session.execute(update(ApiKey).where(ApiKey.id == key.id).values(last_used_at=now))
                await session.commit()
            return Principal(tenant_id=key.tenant_id, role=key.role, key_id=key.id, name=key.name)

    async def list_keys(self, *, tenant_id: str | None = None) -> list[ApiKey]:
        async with self._sessions() as session:
            query = select(ApiKey).order_by(ApiKey.created_at.asc(), ApiKey.id.asc())
            if tenant_id is not None:
                query = query.where(ApiKey.tenant_id == tenant_id)
            rows = (await session.execute(query)).scalars().all()
        return list(rows)

    async def revoke(self, key_id: str, *, tenant_id: str | None = None) -> ApiKey | None:
        async with self._sessions() as session:
            key = await session.get(ApiKey, key_id)
            if key is None or (tenant_id is not None and key.tenant_id != tenant_id):
                return None
            if key.revoked_at is None:
                await session.execute(
                    update(ApiKey).where(ApiKey.id == key_id).values(revoked_at=datetime.now(UTC))
                )
                await session.commit()
                await session.refresh(key)
            return key


class RateLimiter(Protocol):
    """Synchronous token-bucket interface shared by the in-memory and Redis backends."""

    def consume(self, key: str) -> tuple[bool, float]: ...


class TokenBucketRateLimiter:
    """In-memory token bucket keyed by tenant. Single process only; use RedisTokenBucketRateLimiter for replicas."""

    def __init__(self, *, requests_per_minute: int, burst: int) -> None:
        self._rate = requests_per_minute / 60.0
        self._burst = float(burst)
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def consume(self, key: str) -> tuple[bool, float]:
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets.get(key, (self._burst, now))
            tokens = min(self._burst, tokens + (now - last) * self._rate)
            if tokens >= 1.0:
                self._buckets[key] = (tokens - 1.0, now)
                return True, 0.0
            self._buckets[key] = (tokens, now)
            retry_after = (1.0 - tokens) / self._rate
            if len(self._buckets) > 10000:
                cutoff = now - 3600
                self._buckets = {item_key: value for item_key, value in self._buckets.items() if value[1] > cutoff}
            return False, retry_after

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


_REDIS_TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local burst = tonumber(ARGV[2])
local clock = redis.call('TIME')
local now = tonumber(clock[1]) + tonumber(clock[2]) / 1000000
local data = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(data[1])
local ts = tonumber(data[2])
if tokens == nil or ts == nil then
  tokens = burst
  ts = now
end
local elapsed = now - ts
if elapsed < 0 then elapsed = 0 end
tokens = math.min(burst, tokens + elapsed * rate)
local allowed = 0
local retry = 0
if tokens >= 1 then
  tokens = tokens - 1
  allowed = 1
else
  retry = (1 - tokens) / rate
end
redis.call('HSET', key, 'tokens', tostring(tokens), 'ts', tostring(now))
local ttl = math.ceil(((burst / rate) + 60) * 1000)
redis.call('PEXPIRE', key, ttl)
return {allowed, tostring(retry)}
"""


class RedisTokenBucketRateLimiter:
    """Token bucket stored in Redis so every replica shares one per-tenant quota.

    The read-modify-write runs as a single Lua script, and the Redis server clock is used so replica
    clock skew does not change the bucket state. Accepts any client with an ``eval`` method
    (``redis.Redis`` from the optional ``redis`` extra, or a compatible fake in tests).
    """

    def __init__(
        self,
        *,
        requests_per_minute: int,
        burst: int,
        client: Any,
        key_prefix: str = "aih:ratelimit:",
    ) -> None:
        self._rate = requests_per_minute / 60.0
        self._burst = float(burst)
        self._client = client
        self._prefix = key_prefix

    def consume(self, key: str) -> tuple[bool, float]:
        result = self._client.eval(
            _REDIS_TOKEN_BUCKET_LUA,
            1,
            f"{self._prefix}{key}",
            self._rate,
            self._burst,
        )
        allowed = bool(int(result[0]))
        retry_after = float(result[1]) if len(result) > 1 else 0.0
        return allowed, retry_after

    def reset(self) -> None:
        """Delete all buckets under this prefix. Intended for tests and local tooling."""
        keys = list(self._client.scan_iter(match=f"{self._prefix}*"))
        if keys:
            self._client.delete(*keys)


def build_rate_limiter(config: RateLimitConfig) -> RateLimiter:
    """Build the configured rate limiter. Redis is an optional dependency and fails closed."""
    if config.backend == "memory":
        return TokenBucketRateLimiter(requests_per_minute=config.requests_per_minute, burst=config.burst)
    try:
        import redis
    except ImportError as exc:
        raise ConfigError(
            "rate_limit.backend is 'redis' but the optional 'redis' package is not installed; "
            "install enterprise-ai-compliance-harness[redis] or set rate_limit.backend to 'memory'"
        ) from exc
    client = redis.Redis.from_url(
        config.redis_url,
        socket_timeout=config.redis_timeout_seconds,
        socket_connect_timeout=config.redis_timeout_seconds,
        decode_responses=True,
    )
    return RedisTokenBucketRateLimiter(
        requests_per_minute=config.requests_per_minute,
        burst=config.burst,
        client=client,
        key_prefix=config.redis_key_prefix,
    )
