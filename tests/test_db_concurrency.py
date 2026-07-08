# python3
# -*- coding: utf-8 -*-

from datetime import datetime
import asyncio

from sqlalchemy import delete, func, select

from nonebot_plugin_smart_message_storage.db import SessionLocal, init_db, write_session
from nonebot_plugin_smart_message_storage.models import GroupMessage


async def clear_messages() -> None:
    async with SessionLocal() as session:
        await session.execute(delete(GroupMessage))
        await session.commit()


def make_message(index: int) -> GroupMessage:
    return GroupMessage(
        time=datetime.now(),
        self_id=1,
        user_id=10001,
        group_id=20002,
        raw_message=f"fast message {index}",
        sender_nickname="user",
        sender_card="",
        message_id=90000 + index,
        reply_id=None,
    )


def test_write_session_handles_concurrent_message_writes():
    async def run() -> None:
        await init_db()
        await clear_messages()

        async def write_one(index: int) -> None:
            async with write_session() as session:
                session.add(make_message(index))

        await asyncio.gather(*(write_one(index) for index in range(80)))

        async with SessionLocal() as session:
            count = await session.scalar(
                select(func.count()).select_from(GroupMessage).where(GroupMessage.group_id == 20002)
            )
        assert count == 80

    asyncio.run(run())
