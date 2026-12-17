import time
from typing import Union

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from app.config import config
from app.dispatcher import bot

# How long the bot's rights and the chat admin list are cached, in seconds.
CHAT_INFO_TTL = 300
_chat_info: dict[int, tuple[float, bool, set[int]]] = {}


async def _chat_moderation_info(chat_id: int) -> tuple[bool, set[int]]:
    """
    Returns (bot can moderate, chat admin IDs) for a chat, cached for CHAT_INFO_TTL seconds
    so that a busy group does not cost two Bot API calls per message.
    """
    cached = _chat_info.get(chat_id)
    if cached and time.monotonic() - cached[0] < CHAT_INFO_TTL:
        return cached[1], cached[2]

    try:
        admins = await bot.get_chat_administrators(chat_id)
    except (TelegramBadRequest, TelegramForbiddenError):
        _chat_info[chat_id] = (time.monotonic(), False, set())
        return False, set()

    admin_ids = {member.user.id for member in admins}
    me = next((member for member in admins if member.user.id == bot.id), None)
    can_moderate = me is not None and (
        me.status == "creator" or bool(me.can_delete_messages and me.can_restrict_members)
    )
    _chat_info[chat_id] = (time.monotonic(), can_moderate, admin_ids)
    return can_moderate, admin_ids


class IsOwner(Filter):
    """Checking if a user is an owner."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        return query_or_message.from_user.id == config.OWNER


class IsOwnerOrAdmin(Filter):
    """Checking if a user is an administrator or owner."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        m = query_or_message if isinstance(query_or_message, Message) else query_or_message.message

        if m.chat.type != 'private':
            return False

        return query_or_message.from_user.id in config.ADMINS or query_or_message.from_user.id == config.OWNER


class IsAdmin(Filter):
    """Checking if a user is an administrator."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        m = query_or_message if isinstance(query_or_message, Message) else query_or_message.message

        if m.chat.type != 'private':
            return False

        return query_or_message.from_user.id in config.ADMINS


class IsGroup(Filter):
    """Connected group, the bot can delete and restrict, the sender is not the owner, a bot admin or a chat admin."""

    def __init__(self) -> None:
        pass

    async def __call__(self, query_or_message: Union[Message, CallbackQuery]) -> bool:
        m = query_or_message if isinstance(query_or_message, Message) else query_or_message.message
        user = query_or_message.from_user

        if m is None or user is None:
            return False

        if m.chat.type not in ("group", "supergroup") or m.chat.id not in config.GROUPS:
            return False

        if user.id == config.OWNER or user.id in config.ADMINS:
            return False

        can_moderate, chat_admins = await _chat_moderation_info(m.chat.id)
        return can_moderate and user.id not in chat_admins
