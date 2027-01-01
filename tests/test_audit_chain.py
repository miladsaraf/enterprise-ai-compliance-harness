from __future__ import annotations

import asyncio
from pathlib import Path

from sqlalchemy import update

from compliance_harness.db.database import Database
from compliance_harness.db.tables import AuditEvent
from compliance_harness.telemetry.audit import AuditLog, GENESIS_HASH


async def _make_log(tmp_path: Path, signing_key: str | None = None) -> tuple[Database, AuditLog]:
    database = Database(f"sqlite+aiosqlite:///{tmp_path / 'audit.db'}")
    await database.init()
    return database, AuditLog(database.session_factory, signing_key=signing_key)


async def test_chain_is_valid_and_links_hashes(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        first = await log.append("chat_completion", {"a": 1}, request_id="r1", locale="de", risk_level="limited_risk")
        second = await log.append("chat_completion", {"a": 2}, request_id="r2", locale="de", risk_level="limited_risk")
        assert first is not None and second is not None
        assert first.seq == 1 and first.prev_hash == GENESIS_HASH
        assert second.seq == 2 and second.prev_hash == first.event_hash
        verification = await log.verify()
        assert verification.valid is True
        assert verification.event_count == 2
        assert verification.head_hash == second.event_hash
        assert verification.signature_mode == "sha256"
    finally:
        await database.dispose()


async def test_concurrent_appends_keep_chain_linear(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        records = await asyncio.gather(
            *(log.append("chat_completion", {"index": index}, request_id=f"r{index}") for index in range(25))
        )
        assert sorted(record.seq for record in records if record) == list(range(1, 26))
        verification = await log.verify()
        assert verification.valid is True
        assert verification.event_count == 25
    finally:
        await database.dispose()


async def test_tampering_is_detected(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        await log.append("chat_completion", {"step": 1})
        await log.append("chat_completion", {"step": 2})
        await log.append("chat_completion", {"step": 3})
        async with database.session_factory() as session:
            await session.execute(
                update(AuditEvent).where(AuditEvent.seq == 2).values(payload={"step": 99})
            )
            await session.commit()
        verification = await log.verify()
        assert verification.valid is False
        assert verification.broken_at_seq == 2
        assert verification.detail == "event hash mismatch"
    finally:
        await database.dispose()


async def test_hmac_signatures_are_verified(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path, signing_key="super-secret-key")
    try:
        record = await log.append("chat_completion", {"step": 1})
        assert record is not None and record.signature is not None
        assert log.signature_mode == "hmac-sha256"
        verification = await log.verify()
        assert verification.valid is True

        wrong_key_log = AuditLog(database.session_factory, signing_key="other-key")
        wrong = await wrong_key_log.verify()
        assert wrong.valid is False
        assert wrong.detail == "signature mismatch"
    finally:
        await database.dispose()


async def test_empty_log_verifies_with_genesis_head(tmp_path: Path) -> None:
    database, log = await _make_log(tmp_path)
    try:
        verification = await log.verify()
        assert verification.valid is True
        assert verification.event_count == 0
        assert verification.head_hash == GENESIS_HASH
    finally:
        await database.dispose()
