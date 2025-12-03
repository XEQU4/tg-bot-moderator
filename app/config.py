import os

from aiogram.types import BotCommand
from dotenv import load_dotenv


class Config:
    """
    Loads environment variables and stores bot configuration.

    Attributes:
        OWNER (int): Owner user ID
        ADMINS (list[int]): List of admin user IDs.
        GROUPS (list[int]): List of group IDs where bot will work.
        BOT_TOKEN (str): Telegram bot token.
        REDIS_URL (str): Redis connection string.
        REDIS_URL_SCHEDULER (str): Redis connection string (scheduler).
        POSTGRES_URL (str): Postgres connection string.
        DEFAULT_REGEX_RULES (list[tuple[str]]): Regex rules to ban contents.
        DEFAULT_BOT_COMMANDS (list[BotCommand]): Default bot commands for admins and owner.
    """

    def __init__(self):
        load_dotenv()

        owner_raw = os.getenv("OWNER", "")
        self.OWNER = int(os.getenv("OWNER")) if owner_raw else None

        admins_raw = os.getenv("ADMINS", "")
        self.ADMINS = list(map(int, admins_raw.split("/"))) if admins_raw else []

        groups_raw = os.getenv("GROUPS", "")
        self.GROUPS = list(map(int, groups_raw.split("/"))) if groups_raw else []

        self.BOT_TOKEN = os.getenv("BOT_TOKEN")
        self.REDIS_URL = os.getenv("REDIS_URL")
        self.REDIS_URL_SCHEDULER = os.getenv("REDIS_URL_SCHEDULER")
        self.POSTGRES_URL = os.getenv("POSTGRES_URL")

        if self.OWNER is None:
            raise ValueError("OWNER is missing in .env")

        if not self.BOT_TOKEN:
            raise ValueError("BOT_TOKEN is missing in .env")

        if not self.REDIS_URL:
            raise ValueError("REDIS_URL is missing in .env")

        if not self.REDIS_URL_SCHEDULER:
            raise ValueError("REDIS_URL_SCHEDULER is missing in .env")

        if not self.POSTGRES_URL:
            raise ValueError("POSTGRES_URL is missing in .env")

        self.DEFAULT_REGEX_RULES = [
            ("Telegram links", "Блокировка ссылок вида t.me/...", r"t\.me\/[a-zA-Z0-9_]+"),
            ("HTTP links", "Любые http/https ссылки", r"https?://\S+"),
            ("Email", "Email-адреса", r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
            ("Phone numbers", "Номера телефонов (международные)", r"\+?\d{7,15}"),
            ("Crypto wallets", "Простейшие паттерны криптокошельков",
             r"(0x[a-fA-F0-9]{40})|(bc1[a-zA-HJ-NP-Z0-9]{25,39})|(T[a-zA-Z0-9]{33})"),
            ("Social links", "Ссылки на соцсети (insta, vk, fb, ok)",
             r"(instagram\.com|vk\.com|facebook\.com|ok\.ru)\/[^\s]+"),
        ]

        self.DEFAULT_BOT_COMMANDS = [
            BotCommand(
                command="/menu",
                description="меню команд, доступные владельцу/админу бота",
            ),
            BotCommand(
                command="/get_msg",
                description="посмотреть сообщение бана (исп: /get_msg <db_msg_id>)",
            ),
            BotCommand(
                command="/del_msg",
                description="удалить сообщение бана (исп: /del_msg <db_msg_id>)",
            ),
            BotCommand(
                command="/ban",
                description="ограничить пользователя в группах (исп: /ban <tg_user_id>)",
            ),
            BotCommand(
                command="/unban",
                description="убрать ограничение пользователя в группах (исп: /unban <tg_user_id>)",
            ),
        ]


config: Config = Config()
