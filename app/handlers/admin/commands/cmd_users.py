import logging

from aiogram import Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message

from app.db.methods.users import ban_user_in_db, unban_user_from_db, is_user_banned
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.filters.command_filter import Command
from app.utils.user import is_privileged, restrict_user_in_groups, unrestrict_user_in_groups

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.message(Command(['ban']))
async def cmd_ban(message: Message) -> None:
    log.info(f"[HANDLER:ban] user={message.from_user.id}, text='{message.text}'")

    parts = message.text.split()
    if len(parts) < 2:
        return await message.answer(
            text="💡 Используйте команду так: /ban <tg_user_id>\nНапример: /ban 784561378",
            parse_mode=None
        )

    try:
        target_id = int(parts[1])
    except ValueError:
        return await message.answer(
            text="⚠️ Telegram ID пользователя должен быть числом. Например: /ban 784561378"
        )

    log.info(f"[HANDLER:ban] Attempt to ban {target_id}")

    if is_privileged(target_id):
        return await message.answer(text="⚠️ <b>Нельзя забанить владельца или админа бота.</b>")

    try:
        _ = await bot.get_chat(target_id)
        can_access = True
        log.info(f"[HANDLER:ban] Bot can access user={target_id}")
    except (TelegramBadRequest, TelegramForbiddenError):
        can_access = False
        log.warning(f"[HANDLER:ban] Bot CANNOT access user={target_id}")
    except TelegramAPIError as e:
        log.error(f"[HANDLER:ban] Telegram API error: {e}")
        can_access = False

    if can_access:
        result = await restrict_user_in_groups(user_id=target_id, bot=bot)
        await ban_user_in_db(user_id=target_id)

        log.info(f"[HANDLER:ban] User {target_id} restricted and added to DB")
        return await message.answer(
            text="✅ <b>Пользователь был ограничен в группах и добавлен в базу бота.</b>\n\n" + result
        )

    await ban_user_in_db(user_id=target_id)
    log.info(f"[HANDLER:ban] Bot cannot access {target_id}, added to DB only.")

    return await message.answer(
        text="⚠️ <b>Бот не смог получить данные пользователя, но он был добавлен в базу для дальнейшего ограничения "
             "в группах.</b>"
    )


@router.message(Command(['unban']))
async def cmd_unban(message: Message) -> None:
    log.info(f"[HANDLER:unban] user={message.from_user.id}, text='{message.text}'")

    parts = message.text.split()
    if len(parts) < 2:
        return await message.answer(
            text="💡 Используйте команду так: /unban <tg_user_id>\nНапример: /unban 784561378",
            parse_mode=None
        )

    try:
        target_id = int(parts[1])
    except ValueError:
        return await message.answer(
            text="⚠️ Telegram ID пользователя должен быть числом. Например: /unban 784561378"
        )

    log.info(f"[HANDLER:unban] Attempt to unban {target_id}")

    is_banned = await is_user_banned(target_id)

    if is_banned:
        log.info(f"[HANDLER:unban] User {target_id} found in DB, removing restrict...")

        result = await unrestrict_user_in_groups(user_id=target_id, bot=bot)
        await unban_user_from_db(target_id)

        return await message.answer(
            text="✅ <b>Запрет на сообщения снят, пользователь удалён из базы.</b>\n\n" + result
        )

    log.info(f"[HANDLER:unban] User {target_id} NOT in DB, checking Telegram...")

    try:
        await bot.get_chat(target_id)
        can_access = True
        log.info(f"[HANDLER:unban] Bot CAN access {target_id}")
    except (TelegramBadRequest, TelegramForbiddenError):
        can_access = False
        log.warning(f"[HANDLER:unban] Bot CANNOT access {target_id}")
    except TelegramAPIError as e:
        can_access = False
        log.error(f"[HANDLER:unban] Telegram API error: {e}")

    if not can_access:
        return await message.answer(
            text="⚠️ <b>Пользователя нет в базе данных и бот не смог получить доступ к данным "
                 "пользователя для снятия ограничения.</b>"
        )

    result = await unrestrict_user_in_groups(user_id=target_id, bot=bot)
    log.info(f"[HANDLER:unban] Unrestricted user={target_id} even though not in DB")

    return await message.answer(
        text="✅ <b>Пользователя нет в базе данных, но бот получил доступ к данным пользователя "
             "и снял ограничение в группах.</b>\n\n" + result
    )
