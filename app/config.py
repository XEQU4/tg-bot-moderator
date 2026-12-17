import os

from aiogram.types import BotCommand
from dotenv import load_dotenv


def _parse_ids(raw: str) -> list[int]:
    return [int(part) for part in raw.replace(",", "/").split("/") if part.strip()]


class Config:
    """
    Loads environment variables and stores bot configuration.
    ADMINS and GROUPS are separated by "/" (or ","), e.g. ADMINS=111/222.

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
        self.OWNER = int(owner_raw) if owner_raw else None

        admins_raw = os.getenv("ADMINS", "")
        self.ADMINS = _parse_ids(admins_raw)

        groups_raw = os.getenv("GROUPS", "")
        self.GROUPS = _parse_ids(groups_raw)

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
                command="menu",
                description="меню команд для владельца и админов бота",
            ),
            BotCommand(
                command="get_msg",
                description="посмотреть сообщение бана (/get_msg <id>)",
            ),
            BotCommand(
                command="del_msg",
                description="удалить сообщение бана (/del_msg <id>)",
            ),
            BotCommand(
                command="ban",
                description="запретить пользователю писать в группах (/ban <tg_user_id>)",
            ),
            BotCommand(
                command="unban",
                description="снять запрет писать в группах (/unban <tg_user_id>)",
            ),
        ]


config: Config = Config()
