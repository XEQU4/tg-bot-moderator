import contextlib
import logging
from datetime import datetime, timedelta
from urllib.parse import urlparse

import pytz
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BotCommandScopeChat
from apscheduler.jobstores.redis import RedisJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler_di import ContextSchedulerDecorator

from app.config import config
from app.db.methods.admins import get_all_admin_ids_from_db
from app.dispatcher import bot

log = logging.getLogger(__name__)
redis_url = urlparse(config.REDIS_URL_SCHEDULER)

jobstores = {
    "default": RedisJobStore(
        host=redis_url.hostname or "localhost",
        port=redis_url.port or 6379,
        password=redis_url.password,
        db=int(redis_url.path.strip("/") or 0)
    )
}

# Scheduler + DI
scheduler = ContextSchedulerDecorator(AsyncIOScheduler(jobstores=jobstores))
scheduler.ctx.add_instance(bot, declared_class=Bot)


async def add_admins_to_config_from_database() -> None:
    admins = await get_all_admin_ids_from_db()

    counter = 0
    for admin in admins:
        if admin not in config.ADMINS:
            config.ADMINS.append(admin)
            counter += 1

    if counter:
        log.info(f"[SCHEDULER] All admins have been added to the config from the database. Number added: {counter}")
    else:
        log.info("[SCHEDULER] No new admins were found in the database.")

    # Add default bot commands
    commands = config.DEFAULT_BOT_COMMANDS

    for admin_id in config.ADMINS:
        with contextlib.suppress(TelegramBadRequest):
            await bot.set_my_commands(
                commands=commands, scope=BotCommandScopeChat(chat_id=admin_id)
            )
    await bot.set_my_commands(
        commands=commands, scope=BotCommandScopeChat(chat_id=config.OWNER)
    )


async def start_scheduler() -> None:
    """
    Start APScheduler and schedule the startup job that syncs admins and sets the command menu.
    """
    try:
        scheduler.start()

        moscow_tz = pytz.timezone("Europe/Moscow")

        run_date = datetime.now(tz=moscow_tz) + timedelta(seconds=5)
        scheduler.add_job(
            add_admins_to_config_from_database,
            trigger="date",
            run_date=run_date,
            id="startup_adding_admins_to_config_from_database",
            name="Startup Job: Adding new admins to the config",
            replace_existing=True
        )

        log.info("[SCHEDULER] Apscheduler started successfully!")

    except Exception as e:
        log.critical(f"[SCHEDULER] Failed to start apscheduler: {e}")
        raise
