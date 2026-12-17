import asyncio
import contextlib
import logging

from aiogram import Bot
from aiogram.types import ChatPermissions, Message
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramBadRequest,
    TelegramRetryAfter
)

from app.config import config
from app.db.methods.messages import is_message_banned
from app.db.methods.users import ban_user_in_db, is_user_banned
from app.db.methods.groups import get_all_group_ids_from_db
from app.utils.history import delete_recent_messages
from app.utils.notify import send_to_all_bigusers

log = logging.getLogger(__name__)

MUTED = ChatPermissions(can_send_messages=False)
UNMUTED = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
)


def is_channel(sender_id: int) -> bool:
    """Channels (people writing "as a channel") have negative IDs; users have positive ones."""
    return sender_id < 0


async def mute(bot: Bot, chat_id: int, sender_id: int) -> None:
    """A user is forbidden to write; a channel is banned from writing on its behalf in the chat."""
    if is_channel(sender_id):
        await bot.ban_chat_sender_chat(chat_id=chat_id, sender_chat_id=sender_id)
    else:
        await bot.restrict_chat_member(chat_id=chat_id, user_id=sender_id, permissions=MUTED)


async def unmute(bot: Bot, chat_id: int, sender_id: int) -> None:
    if is_channel(sender_id):
        await bot.unban_chat_sender_chat(chat_id=chat_id, sender_chat_id=sender_id)
    else:
        await bot.restrict_chat_member(chat_id=chat_id, user_id=sender_id, permissions=UNMUTED)


def is_privileged(user_id: int) -> bool:
    """Owner and bot admins are never moderated or restricted."""
    return user_id == config.OWNER or user_id in config.ADMINS


async def restrict_in_chat(bot: Bot, chat_id: int, user_id: int) -> None:
    """Mutes the user in one chat, ignoring chats where the bot can no longer do it."""
    with contextlib.suppress(TelegramBadRequest, TelegramForbiddenError):
        await mute(bot, chat_id, user_id)


async def _with_retry(method, **kwargs):
    """Calls a Bot API method, waiting and retrying once if Telegram asks to slow down."""
    try:
        return await method(**kwargs)
    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        return await method(**kwargs)


async def restrict_user_in_groups(user_id: int, bot: Bot) -> str:
    """
    Restricts a user from sending messages in all groups where the bot has admin rights.

    This function iterates through all registered group IDs, attempts to apply
    a full message restriction to the user, logs the result for each group,
    handles Telegram API errors, rate limits, and unexpected exceptions.

    Args:
        user_id (int): Telegram user ID to restrict.
        bot (Bot): Instance of the bot used to perform API requests.

    Returns:
        str: A formatted report containing successful and failed restrictions.
    """

    log.info(f"[restrict_user_in_groups] Started restricting user {user_id} in all groups")
    group_ids = await get_all_group_ids_from_db()

    try:
        deleted = await delete_recent_messages(user_id, bot)
    except Exception as e:
        log.exception(f"[restrict_user_in_groups] Failed to delete recent messages of {user_id}: {e}")
        deleted = 0

    succeeded = []
    failed = []

    for group_id in group_ids:
        try:
            await _with_retry(mute, bot=bot, chat_id=group_id, sender_id=user_id)

            log.info(f"[restrict_user_in_groups] User {user_id} successfully restricted in group {group_id}")
            succeeded.append(group_id)

        except TelegramRetryAfter as e:
            log.warning(
                f"[restrict_user_in_groups] Rate limit reached while restricting user {user_id} in group {group_id}. "
                f"Waiting {e.retry_after} seconds."
            )
            await asyncio.sleep(e.retry_after)
            failed.append((group_id, f"Лимит: {e.retry_after} сек."))
            continue

        except TelegramForbiddenError as e:
            log.warning(
                f"[restrict_user_in_groups] Insufficient rights to restrict user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, "<i>Нет прав / бот не админ / бот кикнут</i>"))
            continue

        except TelegramBadRequest as e:
            log.warning(
                f"[restrict_user_in_groups] BadRequest while restricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, "<i>Некорректный чат / пользователь не найден / админ</i>"))
            continue

        except TelegramAPIError as e:
            log.error(
                f"[restrict_user_in_groups] Telegram API error while restricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, f"<i>Ошибка API: {e}</i>"))
            continue

        except Exception as e:
            log.exception(
                f"[restrict_user_in_groups] Unexpected error while restricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, f"<i>Неожиданная ошибка: {e}</i>"))
            continue

    return_text = (
        f"Отчёт об ограничении пользователя <code>{user_id}</code>:\n"
        f"<b>🟢 Успешно: {len(succeeded)}, 🔴 Ошибок: {len(failed)}</b>\n"
        f"🗑 Удалено сообщений пользователя за последние 48 часов: <b>{deleted}</b>\n\n"
    )

    log.info(
        f"[restrict_user_in_groups] Restriction process for user {user_id} completed. "
        f"Successful: {len(succeeded)}, Failed: {len(failed)}"
    )

    if succeeded:
        return_text += "Группы, где ограничение выполнено:\n"
        count = 1
        for i in succeeded:
            return_text += f"{count}. <code>{i}</code>\n"
            count += 1
        return_text += "\n"

        log.info(
            f"[restrict_user_in_groups] Groups where restriction succeeded: {', '.join(map(str, succeeded))}"
        )

    if failed:
        return_text += "Группы, где ограничить не удалось:\n"
        count = 1
        for i in failed:
            return_text += f"{count}. <code>{i[0]}</code>: {i[1]}\n"
            count += 1
        return_text += "\n"

        details = "; ".join(f"{gid} ({reason})" for gid, reason in failed)
        log.warning(
            f"[restrict_user_in_groups] Groups where restriction failed: {details}"
        )

    return return_text


async def unrestrict_user_in_groups(user_id: int, bot: Bot) -> str:
    """
    Removes message restrictions from a user in all groups where the bot has admin rights.

    Args:
        user_id (int): Telegram user ID to unrestrict.
        bot (Bot): Instance of the bot used to perform API requests.

    Returns:
        str: A formatted report containing successful and failed unrestrictions.
    """

    log.info(f"[unrestrict_user_in_groups] Started unrestricting user {user_id} in all groups")
    group_ids = await get_all_group_ids_from_db()

    succeeded = []
    failed = []

    for group_id in group_ids:
        try:
            await _with_retry(unmute, bot=bot, chat_id=group_id, sender_id=user_id)

            log.info(f"[unrestrict_user_in_groups] User {user_id} successfully unrestricted in group {group_id}")
            succeeded.append(group_id)

        except TelegramRetryAfter as e:
            log.warning(
                f"[unrestrict_user_in_groups] Rate limit reached while unrestricting user {user_id} in group {group_id}. "
                f"Waiting {e.retry_after} seconds."
            )
            await asyncio.sleep(e.retry_after)
            failed.append((group_id, f"Лимит: {e.retry_after} сек."))
            continue

        except TelegramForbiddenError as e:
            log.warning(
                f"[unrestrict_user_in_groups] Insufficient rights to unrestrict user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, "Нет прав / бот не админ / бот кикнут"))
            continue

        except TelegramBadRequest as e:
            log.warning(
                f"[unrestrict_user_in_groups] BadRequest while unrestricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, "Некорректный чат / пользователь не найден / админ"))
            continue

        except TelegramAPIError as e:
            log.error(
                f"[unrestrict_user_in_groups] Telegram API error while unrestricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, f"Ошибка API: {e}"))
            continue

        except Exception as e:
            log.exception(
                f"[unrestrict_user_in_groups] Unexpected error while unrestricting user {user_id} in group {group_id}: {e}"
            )
            failed.append((group_id, f"Неожиданная ошибка: {e}"))
            continue

    return_text = (
        f"Отчёт о снятии ограничений с пользователя <code>{user_id}</code>:\n"
        f"<b>🟢 Успешно: {len(succeeded)}, 🔴 Ошибок: {len(failed)}</b>\n\n"
    )

    log.info(
        f"[unrestrict_user_in_groups] Unrestriction process for user {user_id} completed. "
        f"Successful: {len(succeeded)}, Failed: {len(failed)}"
    )

    if succeeded:
        return_text += "Группы, где ограничения сняты:\n"
        for idx, gid in enumerate(succeeded, 1):
            return_text += f"{idx}. <code>{gid}</code>\n"
        return_text += "\n"

        log.info(
            f"[unrestrict_user_in_groups] Groups where unrestriction succeeded: {', '.join(map(str, succeeded))}"
        )

    if failed:
        return_text += "Группы, где снятие ограничений не удалось:\n"
        for idx, (gid, reason) in enumerate(failed, 1):
            return_text += f"{idx}. <code>{gid}</code>: {reason}\n"
        return_text += "\n"

        details = "; ".join(f"{gid} ({reason})" for gid, reason in failed)
        log.warning(
            f"[unrestrict_user_in_groups] Groups where unrestriction failed: {details}"
        )

    return return_text


async def check_message_and_doit(user_id: int, bot: Bot, message: Message):
    """
    Checks whether a user's message triggers a ban rule and performs the required actions.

    - A user already in the ban list: the message is deleted and the user is muted in this chat again.
    - A ban message (content rule) or a regex with "restrict": the message is deleted, the user is muted
      in all groups, added to the ban list, and the owner and admins are notified.
    - A regex without "restrict": only the message is deleted.

    Args:
        user_id (int): Telegram user ID of the message sender.
        bot (Bot): Bot instance used for performing moderation actions.
        message (Message): Incoming Telegram message to evaluate.
    """
    if is_privileged(user_id):
        return

    if await is_user_banned(user_id):
        log.info(f"[check_message_and_doit] User {user_id} is already banned, deleting message")
        with contextlib.suppress(TelegramBadRequest, TelegramForbiddenError):
            await message.delete()
        # Muting here is enough: other groups were handled when the user was banned.
        await restrict_in_chat(bot, message.chat.id, user_id)
        return

    try:
        message_data = await is_message_banned(message)
    except Exception as e:
        log.exception(f"[check_message_and_doit] Failed to check message from user {user_id}: {e}")
        return

    if not message_data["banned"]:
        return

    with contextlib.suppress(TelegramBadRequest, TelegramForbiddenError):
        await message.delete()
    log.info(f"[check_message_and_doit] Message {message.message_id} from {user_id} deleted in chat {message.chat.id}")

    if not message_data["restrict"]:
        return

    result_text = await restrict_user_in_groups(user_id, bot)
    await ban_user_in_db(user_id)
    log.info(f"[check_message_and_doit] User {user_id} restricted and added to the ban list")

    text = "🕵🏻‍♂️ <b>Найдено сообщение для бана пользователя:</b>\n\n"
    if message_data["type"] == "regex":
        text += f"☑️ Сработало правило: <b>Регулярное выражение: {message_data['description']}</b>\n"
    else:
        text += (
            f"☑️ Сработало правило: <b>Сообщение бана: {message_data['description']}</b>\n"
            f"🆔 ID сообщения бана в базе данных: <code>{message_data['id']}</code>\n"
        )
    if is_channel(user_id):
        text += (
            f"📢 Писали от имени канала, ID канала: <code>{user_id}</code>\n\n"
            "📝 Действия бота: <b>сообщение удалено, от имени этого канала больше нельзя писать в группах.</b>\n"
        )
    else:
        text += (
            f"🆔 Telegram ID пользователя: <code>{user_id}</code>\n\n"
            "📝 Действия бота: <b>сообщение удалено, пользователю запрещено писать в группах.</b>\n"
        )
    text += result_text
    if message_data["id"] is not None:
        text += f"<i>💡 Посмотреть сообщение бана: <code>/get_msg {message_data['id']}</code></i>\n"
    text += f"<i>💡 Разбанить пользователя: <code>/unban {user_id}</code></i>\n"

    await send_to_all_bigusers(bot, text)
