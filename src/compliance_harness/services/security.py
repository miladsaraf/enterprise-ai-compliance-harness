from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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


class TokenBucketRateLimiter:
    """In-memory token bucket keyed by tenant. The synchronous consume() interface allows a Redis backend."""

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
