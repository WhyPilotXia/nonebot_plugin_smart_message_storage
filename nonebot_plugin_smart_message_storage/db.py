# python3
# -*- coding: utf-8 -*-

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import config
from .models import Base

SQLITE_BUSY_TIMEOUT_SECONDS = 30
SQLITE_BUSY_TIMEOUT_MS = SQLITE_BUSY_TIMEOUT_SECONDS * 1000


def _async_db_url(url: str) -> str:
    if url.startswith("sqlite+"):
        return url
    if url.startswith("sqlite:///"):
        return url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
    if url == "sqlite://":
        return "sqlite+aiosqlite://"
    return url


def _sqlite_connect_args(url: str) -> dict[str, int]:
    if url.startswith("sqlite"):
        return {"timeout": SQLITE_BUSY_TIMEOUT_SECONDS}
    return {}


_db_url = _async_db_url(config.message_db_url)
engine = create_async_engine(
    _db_url,
    echo=False,
    future=True,
    connect_args=_sqlite_connect_args(_db_url),
)
SessionLocal = async_sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
_write_lock = asyncio.Lock()


if _db_url.startswith("sqlite"):

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


@asynccontextmanager
async def write_session() -> AsyncIterator[AsyncSession]:
    async with _write_lock:
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise


async def init_db() -> None:
    async with _write_lock:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
