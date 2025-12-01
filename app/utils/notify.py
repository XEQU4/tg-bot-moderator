import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from app.config import config

log = logging.getLogger(__name__)


async def send_to_all_admins(bot: Bot, text: str) -> None:
    """
    Send a message to all admins from config.ADMINS.

    :param bot: Bot instance.
    :param text: Message text (can include HTML).
    """
    log.debug(f"[send_to_all_admins] Messages to admins: admins: {config.ADMINS} | text: \n\n{text}")

    for admin_id in config.ADMINS:
        try:
            await bot.send_message(admin_id, text)
        except TelegramForbiddenError:
            log.warning(f"Cannot send message to admin {admin_id} — bot blocked or no start.")
        except TelegramBadRequest as e:
            log.error(f"Failed to send message to admin {admin_id}: {e}")


async def send_to_all_bigusers(bot: Bot, text: str) -> None:
    """
    Send a message to all admins from config.ADMINS and to the Owner from config.OWNER.

    :param bot: Bot instance.
    :param text: Message text (can include HTML).
    """
    log.debug(f"[send_to_all_bigusers] Messages to bigusers: admins: {config.ADMINS} | owner: {config.OWNER} | text: \n\n{text}")

    for admin_id in config.ADMINS:
        try:
            await bot.send_message(admin_id, text)
        except TelegramForbiddenError:
            log.warning(f"Cannot send message to admin {admin_id} — bot blocked or no start.")
        except TelegramBadRequest as e:
            log.error(f"Failed to send message to admin {admin_id}: {e}")

    try:
        await bot.send_message(config.OWNER, text)
    except TelegramForbiddenError:
        log.warning(f"Cannot send message to owner {config.OWNER} — bot blocked or no start.")
    except TelegramBadRequest as e:
        log.error(f"Failed to send message to owner {config.OWNER}: {e}")


async def send_to_user(bot: Bot, text: str, user_id: str | int) -> bool:
    """
    Send a message to the user.

    :param bot: Bot instance.
    :param text: Message text (can include HTML).
    :param user_id: Telegram ID of the target user.
    """
    log.debug(f"[send_to_user] Message to user: user_id: {user_id} | text: \n\n{text}")

    try:
        await bot.send_message(user_id, text)
    except TelegramForbiddenError:
        log.warning(f"Cannot send message to user {user_id} — bot blocked or no start.")
        return False
    except TelegramBadRequest as e:
        log.error(f"Failed to send message to user {user_id}: {e}")
        return False
    return True
