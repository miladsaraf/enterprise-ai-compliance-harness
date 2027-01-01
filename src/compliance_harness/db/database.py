from __future__ import annotations

from pathlib import Path

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from compliance_harness.db.tables import Base

_SQLITE_PREFIXES = ("sqlite+aiosqlite:///", "sqlite:///")


class Database:
    """Async SQLAlchemy 2.0 engine and session factory."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._prepare_sqlite_path()
        engine_kwargs: dict[str, object] = {"echo": False, "future": True}
        is_sqlite = url.startswith("sqlite")
        if is_sqlite:
            engine_kwargs["connect_args"] = {"timeout": 30}
        self.engine: AsyncEngine = create_async_engine(url, **engine_kwargs)
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(self.engine, expire_on_commit=False)
        if is_sqlite:
            self._enable_sqlite_pragmas()

    def _prepare_sqlite_path(self) -> None:
        for prefix in _SQLITE_PREFIXES:
            if not self.url.startswith(prefix):
                continue
            raw_path = self.url[len(prefix) :]
            if not raw_path or raw_path == ":memory:" or raw_path.startswith("file:"):
                return
            Path(raw_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
            return

    def _enable_sqlite_pragmas(self) -> None:
        @event.listens_for(self.engine.sync_engine, "connect")
        def _set_pragmas(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA busy_timeout=5000")
            finally:
                cursor.close()

    async def init(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self.engine.dispose()
