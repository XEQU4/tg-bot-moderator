import asyncio
import logging

from aiogram import Bot
from aiogram.types import ChatPermissions, Message
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramBadRequest,
    TelegramRetryAfter
)

from app.db.methods.message import is_banned
from app.db.methods.user import ban_user_in_db
from app.db.methods.groups import get_all_group_ids
from app.utils.notify import send_to_all_bigusers

log = logging.getLogger(__name__)


async def restrict_user_in_groups(user_id: int, bot: Bot) -> str:
    log.info(f"Начато ограничение пользователя {user_id} во всех группах")
    group_ids = await get_all_group_ids()

    succeeded = []
    failed = []

    for group_id in group_ids:
        try:
            await bot.restrict_chat_member(
                chat_id=group_id,
                user_id=user_id,
                permissions=ChatPermissions(can_send_messages=False)
            )

            log.info(f"Пользователь {user_id} успешно ограничен в группе {group_id}")
            succeeded.append(group_id)

        except TelegramRetryAfter as e:
            log.warning(
                f"Лимит запросов при ограничении пользователя {user_id} в группе {group_id}. "
                f"Ожидание {e.retry_after} сек."
            )
            await asyncio.sleep(e.retry_after)
            failed.append((group_id, f"Лимит: {e.retry_after} сек."))
            continue

        except TelegramForbiddenError as e:
            log.warning(
                f"Нет прав для ограничения пользователя {user_id} в группе {group_id}: {e}"
            )
            failed.append((group_id, "Нет прав / бот не админ / бот кикнут"))
            continue

        except TelegramBadRequest as e:
            log.warning(
                f"BadRequest при ограничении пользователя {user_id} в группе {group_id}: {e}"
            )
            failed.append((group_id, "Некорректный чат / пользователь не найден / админ"))
            continue

        except TelegramAPIError as e:
            log.error(
                f"Ошибка Telegram API при ограничении пользователя {user_id} в группе {group_id}: {e}"
            )
            failed.append((group_id, f"Ошибка API: {e}"))
            continue

        except Exception as e:
            log.exception(
                f"Неожиданная ошибка при ограничении пользователя {user_id} в группе {group_id}: {e}"
            )
            failed.append((group_id, f"Неожиданная ошибка: {e}"))
            continue

    return_text = (
        f"Отчет об ограничений пользователя {user_id}:\n"
        f"🟢 Успешно: {len(succeeded)}, 🔴 Ошибок: {len(failed)}\n\n"
    )

    log.info(
        f"Ограничение пользователя {user_id} завершено. "
        f"Успешно: {len(succeeded)}, Ошибок: {len(failed)}"
    )

    if succeeded:
        return_text += f"Группы, где ограничение выполнено:\n"
        count = 1
        for i in succeeded:
            return_text += f"{count}. <code>{i}</code>\n"
            count += 1
        return_text += "\n"

        log.info(f"Группы, где ограничение выполнено: {', '.join(map(str, succeeded))}")

    if failed:
        return_text += f"Группы, где ограничение не удалось:\n"
        count = 1
        for i in failed:
            return_text += f"{count}. <code>{i[0]}</code>: {i[1]}\n"
            count += 1
        return_text += "\n"

        details = "; ".join(f"{gid} ({reason})" for gid, reason in failed)
        log.warning(f"Группы, где ограничение не удалось: {details}")

    return return_text


async def check_message_and_doit(user_id: int, bot: Bot, message: Message):
    try:
        log.debug(f"Запуск проверки сообщения от пользователя {user_id}")
        message_data = await is_banned(message)
        log.debug(f"Результат проверки is_banned для user {user_id}: {message_data}")

        if message_data['banned']:
            text = (
                f"🕵🏻‍♂️ <b>Найдено сообщение для бана пользователя: </b>\n\n"
            )

            if message_data['type'] != 'regex':
                result_text = await restrict_user_in_groups(user_id, bot)
                log.info(f"Итоговый результат ограничения пользователя {user_id}:\n{result_text}")
                await ban_user_in_db(user_id)
                log.info(f"Пользователь {user_id} добавлен в базу банов")

                text += (
                    f"☑️ Проверка прошла через: Сообщения бана: {message_data['description']}\n"
                    f"🆔 ID сообщения бана в базе данных: {message_data['id']}\n"
                    f"🆔 Телеграмм ID пользователя: {user_id}\n\n"
                    f"📝 Действия бота после обнаружения: Ограничение пользователя в отправке сообщений в группах\n"
                    f"{result_text}"
                    f"<i>💡 Для просмотра сообщения бана вопсользуйтесь командой – "
                    f"<code>/get_msg {message_data['id']}</code></i>\n"
                    f"<i>💡 Для разбана пользователя вопсользуйтесь командой – "
                    f"<code>/unban {user_id}</code></i>\n"
                )

                await send_to_all_bigusers(bot, text)

            else:
                if message_data['restrict']:
                    result_text = "Ограничение пользователя в отправке сообщений в группах\n"
                    result_text += await restrict_user_in_groups(user_id, bot)
                    log.info(f"Итоговый результат ограничения пользователя {user_id}:\n{result_text}")
                    result_text += (
                        f"<i>💡 Для разбана пользователя воспользуйтесь командой – "
                        f"<code>/unban {user_id}</code></i>\n"
                    )
                    await ban_user_in_db(user_id)
                    log.info(f"Пользователь {user_id} добавлен в базу банов")
                else:
                    result_text = "Удаление сообщения"
                    await message.delete()
                    log.info(f"Сообщение {message.message_id} от {user_id} удалено в группе {message.chat.id}")

                text += (
                    f"☑️ Проверка прошла через: Регулярные выражения: {message_data['description']}\n"
                    f"🆔 Телеграмм ID пользователя: {user_id}\n\n"
                    f"📝 Действия бота после обнаружения: {result_text}"
                )

                await send_to_all_bigusers(bot, text)
                log.info(f"Отправлено уведомление bigusers о бане user {user_id}")

    except Exception as e:
        log.exception(f"Ошибка в check_message_and_doit для user {user_id}: {e}")
