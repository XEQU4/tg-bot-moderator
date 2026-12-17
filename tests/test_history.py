import asyncio

from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import DeleteMessages

from app.utils import history


class FakeRedis:
    """The few sorted-set commands history.py uses."""

    def __init__(self):
        self.data: dict[str, dict[str, float]] = {}

    async def zadd(self, key, mapping):
        self.data.setdefault(key, {}).update(mapping)

    async def zremrangebyscore(self, key, low, high):
        items = self.data.get(key, {})
        for member in [m for m, score in items.items() if low <= score <= high]:
            del items[member]

    async def zrangebyscore(self, key, low, high):
        high = float("inf") if high == "+inf" else high
        items = self.data.get(key, {})
        return [m for m, score in sorted(items.items(), key=lambda kv: kv[1]) if low <= score <= high]

    async def expire(self, key, seconds):
        pass

    async def delete(self, key):
        self.data.pop(key, None)


class FakeBot:
    def __init__(self, failing_chat=None):
        self.calls = []
        self.failing_chat = failing_chat

    async def delete_messages(self, chat_id, message_ids):
        if chat_id == self.failing_chat:
            raise TelegramBadRequest(DeleteMessages(chat_id=chat_id, message_ids=message_ids), "no rights")
        self.calls.append((chat_id, list(message_ids)))
        return True


def test_only_last_48_hours_are_kept(monkeypatch):
    monkeypatch.setattr(history, "redis_client", FakeRedis())
    now = 1_000_000.0

    async def scenario():
        await history.remember_message(7, -100, 1, now=now - history.HISTORY_TTL - 10)  # too old
        await history.remember_message(7, -100, 2, now=now - 60)
        await history.remember_message(7, -200, 5, now=now)
        await history.remember_message(7, -200, 5, now=now)  # edited message, same ID
        return await history.recent_messages(7, now=now)

    assert asyncio.run(scenario()) == {-100: [2], -200: [5]}


def test_ban_deletes_messages_in_every_group_in_batches(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(history, "redis_client", fake)
    bot = FakeBot(failing_chat=-300)

    async def scenario():
        for message_id in range(1, 151):
            await history.remember_message(7, -100, message_id)
        await history.remember_message(7, -200, 9)
        await history.remember_message(7, -300, 1)  # bot lost its rights there
        return await history.delete_recent_messages(7, bot)

    deleted = asyncio.run(scenario())
    assert deleted == 151
    assert [(chat, len(ids)) for chat, ids in bot.calls] == [(-100, 100), (-100, 50), (-200, 1)]
    assert fake.data == {}
