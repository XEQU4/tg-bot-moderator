import logging

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, ReplyKeyboardMarkup

log = logging.getLogger(__name__)


async def edit_text(query_message: CallbackQuery | Message,
                    text: str,
                    markup: InlineKeyboardMarkup | ReplyKeyboardMarkup,
                    handler: str):
    if isinstance(query_message, CallbackQuery):
        try:
            await query_message.message.edit_text(text=text, reply_markup=markup, parse_mode=ParseMode.HTML)
        except TelegramBadRequest as e:
            log.warning(f"[HANDLER:{handler}] edit_text failed, fallback to answer. error={e}")
            if e.message == "Bad Request: message to edit not found":
                await query_message.message.answer(text=text, reply_markup=markup, parse_mode=ParseMode.HTML)
            elif e.message == ("Bad Request: message is not modified: specified new message content and "
                               "reply markup are exactly the same as a current content and reply markup "
                               "of the message"):
                await query_message.answer()
    else:
        await query_message.answer(text=text, reply_markup=markup, parse_mode=ParseMode.HTML)


async def send_banned_content_to_user(user_id: int, rule_data: dict, bot: Bot):
    """
    Sends content stored in banned_content table to the user.

    Args:
        user_id (int): Telegram user ID to send the content to.
        rule_data (dict): One row from banned_content table.
            Expected keys:
            - type: text/photo/video/sticker/gif/voice/document
            - pattern: pattern string (text or file_id)
        bot (Bot): Bot instance.
    """

    content_type = rule_data.get("type")
    pattern = rule_data.get("pattern")

    try:
        if content_type == "text":
            await bot.send_message(chat_id=user_id, text=pattern)

        elif content_type == "photo":
            await bot.send_photo(chat_id=user_id, photo=pattern)

        elif content_type == "video":
            await bot.send_video(chat_id=user_id, video=pattern)

        elif content_type == "sticker":
            await bot.send_sticker(chat_id=user_id, sticker=pattern)

        elif content_type == "gif":
            # Telegram считает gif = animation
            await bot.send_animation(chat_id=user_id, animation=pattern)

        elif content_type == "voice":
            await bot.send_voice(chat_id=user_id, voice=pattern)

        elif content_type == "document":
            await bot.send_document(chat_id=user_id, document=pattern)

        else:
            await bot.send_message(
                chat_id=user_id,
                text=f"Неизвестный тип контента: {content_type}"
            )

    except Exception as e:
        log.exception(f"[send_banned_content_to_user] Error sending content: {e}")
        await bot.send_message(
            chat_id=user_id,
            text=f"⛔️ Произошла ошибка при отправке контента: {e}"
        )
