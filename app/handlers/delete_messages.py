import logging

from aiogram import Router
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.types import Message

from app.filters.chat_filters import IsGroup
from app.utils.history import remember_message
from app.utils.user import check_message_and_doit

router = Router()
router.message.filter(IsGroup())
router.edited_message.filter(IsGroup())
log = logging.getLogger(__name__)


@router.message()
@router.edited_message()
async def group_message_handler(message: Message):
    bot = message.bot
    user_id = message.from_user.id if message.from_user else None

    if not user_id:
        return

    # Bots, anonymous admins and channel posts are not moderated
    if message.from_user.is_bot or message.sender_chat:
        return

    # Remember the message so it can be deleted if the user gets banned within 48 hours
    try:
        await remember_message(user_id, message.chat.id, message.message_id)
    except Exception as e:
        log.warning(f"[group_message_handler] Could not store message history: {e}")

    try:
        await check_message_and_doit(user_id, bot, message)

    except (TelegramForbiddenError, TelegramBadRequest):
        pass

    except Exception as e:
        log.warning(f"[group_message_handler] Unexpected error: {e}")
