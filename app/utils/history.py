"""
Recent message history of group members, kept in Redis.

Telegram does not let bots read chat history, and messages older than 48 hours cannot be deleted
anyway. So the bot remembers the IDs of messages it sees from regular members for 48 hours and,
when someone is banned, deletes those messages in every group.
"""

import logging
import time
from collections import defaultdict

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from app.redis.redis_client import redis_client

log = logging.getLogger(__name__)

# Telegram only allows deleting messages younger than 48 hours.
HISTORY_TTL = 48 * 60 * 60
# deleteMessages accepts at most 100 IDs per call.
DELETE_BATCH = 100


def _key(user_id: int) -> str:
    return f"history:{user_id}"


async def remember_message(user_id: int, chat_id: int, message_id: int, now: float | None = None) -> None:
    """Stores the message ID; entries older than 48 hours are dropped."""
    now = time.time() if now is None else now
    key = _key(user_id)
    await redis_client.zadd(key, {f"{chat_id}:{message_id}": now})
    await redis_client.zremrangebyscore(key, 0, now - HISTORY_TTL)
    await redis_client.expire(key, HISTORY_TTL)


async def recent_messages(user_id: int, now: float | None = None) -> dict[int, list[int]]:
    """Message IDs of the user from the last 48 hours, grouped by chat."""
    now = time.time() if now is None else now
    entries = await redis_client.zrangebyscore(_key(user_id), now - HISTORY_TTL, "+inf")
    by_chat: dict[int, list[int]] = defaultdict(list)
    for entry in entries:
        chat_id, message_id = entry.split(":", 1)
        by_chat[int(chat_id)].append(int(message_id))
    return dict(by_chat)


async def delete_recent_messages(user_id: int, bot: Bot) -> int:
    """
    Deletes the user's messages from the last 48 hours in all groups.

    :return: number of messages the bot asked Telegram to delete
    """
    by_chat = await recent_messages(user_id)
    deleted = 0

    for chat_id, message_ids in by_chat.items():
        for start in range(0, len(message_ids), DELETE_BATCH):
            batch = message_ids[start:start + DELETE_BATCH]
            try:
                await bot.delete_messages(chat_id=chat_id, message_ids=batch)
                deleted += len(batch)
            except (TelegramBadRequest, TelegramForbiddenError) as e:
                log.warning(f"[history] Could not delete {len(batch)} messages of {user_id} in {chat_id}: {e}")

    await redis_client.delete(_key(user_id))
    log.info(f"[history] Deleted {deleted} recent messages of user {user_id} in {len(by_chat)} chats")
    return deleted
