import logging

from aiogram import Router
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.types import Message

from app.filters.chat_filters import IsGroup
from app.utils.user import check_message_and_doit

router = Router()
router.message.filter(IsGroup())
router.callback_query.filter(IsGroup())
log = logging.getLogger(__name__)


@router.message()
async def group_message_handler(message: Message):
    bot = message.bot
    user_id = message.from_user.id if message.from_user else None

    if not user_id:
        return

    if message.from_user.is_bot:
        return

    try:
        await check_message_and_doit(user_id, bot, message)

    except (TelegramForbiddenError, TelegramBadRequest):
        # Могут быть ошибки, если у бота нет прав удалить или ограничивать
        pass

    except Exception as e:
        log.warning(f"[group_message_handler] Unexpected error: {e}")
