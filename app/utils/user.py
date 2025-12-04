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

from app.db.methods.messages import is_message_banned
from app.db.methods.users import ban_user_in_db, is_user_banned
from app.db.methods.groups import get_all_group_ids_from_db
from app.utils.notify import send_to_all_bigusers

log = logging.getLogger(__name__)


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

    succeeded = []
    failed = []

    for group_id in group_ids:
        try:
            await bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=ChatPermissions(can_send_messages=False)
            )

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
        f"Отчет об ограничений пользователя <code>{user_id}</code>:\n"
        f"<b>🟢 Успешно: {len(succeeded)}, 🔴 Ошибок: {len(failed)}</b>\n\n"
    )

    log.info(
        f"[restrict_user_in_groups] Restriction process for user {user_id} completed. "
        f"Successful: {len(succeeded)}, Failed: {len(failed)}"
    )

    if succeeded:
        return_text += f"ID групп, где ограничение выполнено:\n"
        count = 1
        for i in succeeded:
            return_text += f"{count}. <code>{i}</code>\n"
            count += 1
        return_text += "\n"

        log.info(
            f"[restrict_user_in_groups] Groups where restriction succeeded: {', '.join(map(str, succeeded))}"
        )

    if failed:
        return_text += f"ID групп, где ограничение не удалось:\n"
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
            await bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=ChatPermissions(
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
            )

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
        f"Отчет о снятии ограничений с пользователя <code>{user_id}</code>:\n"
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

    The function:
    - Evaluates the message using `is_banned`
    - Either deletes the message or restricts the user in all groups
    - Adds the user to the ban database if needed
    - Notifies all privileged users about the action
    - Logs all operations and errors

    Args:
        user_id (int): Telegram user ID of the message sender.
        bot (Bot): Bot instance used for performing moderation actions.
        message (Message): Incoming Telegram message to evaluate.

    Returns:
        None
    """

    try:
        already_banned = await is_user_banned(user_id)

        if already_banned:
            log.info(f"[check_message_and_doit] User {user_id} is already banned. Reinforcing restrictions.")

            # Удаляем сообщение, если можем
            with contextlib.suppress(Exception):
                await message.delete()
                log.info(
                    f"[check_message_and_doit] Auto-deleted message {message.message_id} from banned user {user_id}"
                )

            # Повторное ограничение во всех группах
            result_text = await restrict_user_in_groups(user_id, bot)
            log.info(f"[check_message_and_doit] Restrictions re-applied for banned user {user_id}: {result_text}")

            return  # пользователь уже забанен, дальнейшая проверка не нужна

    except Exception as e:
        log.exception(f"[check_message_and_doit] Failed to process already-banned user {user_id}: {e}")

    try:
        log.debug(f"[check_message_and_doit] Started message check for user {user_id}")
        message_data = await is_message_banned(message)
        log.debug(f"[check_message_and_doit] is_banned check result for user {user_id}: {message_data}")

        if message_data['banned']:
            text = (
                f"🕵🏻‍♂️ <b>Найдено сообщение для бана пользователя: </b>\n\n"
            )

            if message_data['type'] != 'regex':
                result_text = await restrict_user_in_groups(user_id, bot)
                log.info(f"[check_message_and_doit] Final restriction result for user {user_id}:\n{result_text}")
                await ban_user_in_db(user_id)
                log.info(f"[check_message_and_doit] User {user_id} added to ban database")

                text += (
                    f"☑️ Проверка прошла через: <b>Сообщения бана: {message_data['description']}</b>\n"
                    f"🆔 ID сообщения бана в базе данных: <code>{message_data['id']}</code>\n"
                    f"🆔 Телеграмм ID пользователя: <code>{user_id}</code>\n\n"
                    f"📝 Действия бота после обнаружения: <b>Ограничение пользователя в отправке сообщений в "
                    f"группах.</b>\n{result_text}"
                    f"<i>💡 Для просмотра сообщения бана воспользуйтесь командой – "
                    f"<code>/get_msg {message_data['id']}</code></i>\n"
                    f"<i>💡 Для разбана пользователя воспользуйтесь командой – "
                    f"<code>/unban {user_id}</code></i>\n"
                )

                await send_to_all_bigusers(bot, text)

            else:
                if message_data['restrict']:
                    result_text = "<b>Ограничение пользователя в отправке сообщений в группах.</b>\n"
                    result_text += await restrict_user_in_groups(user_id, bot)
                    log.info(f"[check_message_and_doit] Final restriction result for user {user_id}:\n{result_text}")
                    result_text += (
                        f"<i>💡 Для разбана пользователя воспользуйтесь командой – "
                        f"<code>/unban {user_id}</code></i>\n"
                    )
                    await ban_user_in_db(user_id)
                    log.info(f"[check_message_and_doit] User {user_id} added to ban database")
                else:
                    result_text = "Удаление сообщения"
                    await message.delete()
                    log.info(f"[check_message_and_doit] Message {message.message_id} from {user_id} deleted in chat {message.chat.id}")

                text += (
                    f"☑️ Проверка прошла через: <b>Регулярные выражения: {message_data['description']}</b>\n"
                    f"🆔 Телеграмм ID пользователя: <code>{user_id}</code>\n\n"
                    f"📝 Действия бота после обнаружения: <b>{result_text}</b>"
                )

                await send_to_all_bigusers(bot, text)
                log.info(f"[check_message_and_doit] Notification sent to bigusers about ban of user {user_id}")

    except Exception as e:
        log.exception(f"[check_message_and_doit] Error in check_message_and_doit for user {user_id}: {e}")
