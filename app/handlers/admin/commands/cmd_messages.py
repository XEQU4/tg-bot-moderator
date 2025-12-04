import logging

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.filters.command_filter import Command
from app.db.methods.messages import get_banned_content_by_id, delete_banned_content
from app.utils.check import get_russian_msg_type, get_russian_msg_match_type
from app.utils.text import send_banned_content_to_user

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.message(Command(['get_msg']))
@router.callback_query(F.data.startswith(f'get_banned_msg-'))
async def cmd_get_msg(query_message: Message | CallbackQuery) -> None:
    if isinstance(query_message, CallbackQuery):
        callback: CallbackQuery = query_message
        user_id = callback.from_user.id

        log.info(f"[HANDLER:get_msg][CB] user={user_id}, data='{callback.data}'")

        try:
            banned_msg_id = int(callback.data.split('-', maxsplit=1)[1])
            log.debug(f"[HANDLER:get_msg][CB] Parsed banned_msg_id={banned_msg_id}")
        except Exception:
            log.warning(f"[HANDLER:get_msg][CB] Failed to parse banned_msg_id from data='{callback.data}'")
            return await callback.answer("ID повреждён или неверный.", show_alert=True)

        message = callback.message
        await query_message.answer()

    else:
        message: Message = query_message
        user_id = message.from_user.id

        log.info(f"[HANDLER:get_msg][MSG] user={user_id}, raw_text='{message.text}'")

        parts = message.text.split()
        if len(parts) < 2:
            log.warning(f"[HANDLER:get_msg][MSG] No ID argument by user={user_id}")
            return await message.answer(
                "💡 Используйте команду так: /get_msg [ID]\nНапример: /get_msg 7"
            )

        try:
            banned_msg_id = int(parts[1])
            log.debug(f"[HANDLER:get_msg][MSG] Parsed banned_msg_id={banned_msg_id}")
        except ValueError:
            log.warning(f"[HANDLER:get_msg][MSG] Invalid ID format by {user_id}: '{parts[1]}'")
            return await message.answer(
                "⚠️ ID сообщения бана должно быть числом. Например: /get_msg 7"
            )

    log.info(f"[HANDLER:get_msg] Fetching banned_msg_id={banned_msg_id}")
    banned_msg_data = await get_banned_content_by_id(banned_msg_id)

    if banned_msg_data is None:
        log.warning(f"[HANDLER:get_msg] banned_msg_id={banned_msg_id} not found")
        return await message.answer(
            "⚠️ <b>В базе данных бота нету сообщения бана с таким ID.</b>"
        )

    log.info(f"[HANDLER:get_msg] Found banned_msg_id={banned_msg_id}, type={banned_msg_data['type']}")

    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    text = (
        f"📝 <b>Данные сообщения бана:</b>\n\n"
        f"1. ID: <code>{banned_msg_id}</code>\n"
        f"2. Телеграм ID автора: <code>{banned_msg_data['added_by']}</code>\n"
        f"3. Дата добавления: <code>{banned_msg_data['created_at']}</code>\n"
        f"4. Тип сообщения бана: <code>{get_russian_msg_type(banned_msg_data['type'])}</code>\n"
        f"5. Тип проверки сообщений: <code>{get_russian_msg_match_type(banned_msg_data['match_type'])}</code>"
    )

    await message.answer(text=text)

    log.info(f"[HANDLER:get_msg] Sending banned content to user={user_id}")

    await send_banned_content_to_user(
        user_id=user_id,
        rule_data=banned_msg_data,
        bot=bot
    )

    log.info(f"[HANDLER:get_msg] Completed for user={user_id}, banned_msg_id={banned_msg_id}")
    return None


@router.message(Command(['del_msg']))
async def cmd_del_msg(message: Message) -> None:
    log.info(f"[HANDLER:del_msg] user={message.from_user.id}, raw_text='{message.text}'")

    parts = message.text.split()
    if len(parts) < 2:
        log.warning(f"[HANDLER:del_msg] No ID argument provided by user={message.from_user.id}")
        return await message.answer(
            text="💡 Используйте команду так: /del_msg [ID]\nНапример: /del_msg 7"
        )

    try:
        banned_msg_id = int(parts[1])
        log.debug(f"[HANDLER:del_msg] Parsed banned_msg_id={banned_msg_id}")
    except ValueError:
        log.warning(f"[HANDLER:del_msg] Invalid ID format by user={message.from_user.id}, value='{parts[1]}'")
        return await message.answer(
            text="⚠️ ID сообщения бана должно быть числом. Например: /del_msg 7"
        )

    log.info(f"[HANDLER:del_msg] Fetching banned_msg_id={banned_msg_id}")
    banned_msg_data = await get_banned_content_by_id(banned_msg_id)

    if banned_msg_data is None:
        log.warning(f"[HANDLER:del_msg] banned_msg_id={banned_msg_id} not found in DB")
        return await message.answer(
            text="⚠️ <b>В базе данных бота нету сообщения бана с таким ID.</b>"
        )

    log.info(f"[HANDLER:del_msg] Deleting banned_msg_id={banned_msg_id}")
    deleted = await delete_banned_content(banned_msg_id)

    if deleted:
        log.info(f"[HANDLER:del_msg] Successfully deleted banned_msg_id={banned_msg_id}")
        return await message.answer(
            text=f"✅ <b>Сообщение бана с ID – {banned_msg_id} удалено.</b>"
        )
    else:
        log.error(f"[HANDLER:del_msg] delete_banned_content returned False for banned_msg_id={banned_msg_id}")
        return await message.answer(
            text="⚠️ <b>Не удалось удалить запись. Возможно, произошла ошибка базы данных.</b>"
        )
