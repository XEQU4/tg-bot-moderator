import logging

from asyncpg import exceptions

from app.db.pool import db

log = logging.getLogger(__name__)


async def create_tables() -> None:
    log.info("[DB] Initializing database tables...")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        try:
            async with conn.transaction():
                # Creating table users
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id BIGINT PRIMARY KEY,
                        status TEXT NOT NULL CHECK (status IN ('admin','owner','banned'))
                    );
                    """
                )

                # Creating table groups
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS groups (
                        group_id BIGINT PRIMARY KEY
                    );
                    """
                )

                # Creating table banned_content
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS banned_content (
                        id BIGSERIAL PRIMARY KEY,
                        type TEXT NOT NULL,        -- text, photo, video, sticker, gif, voice, document
                        match_type TEXT NOT NULL,  -- exact, substring, link, file_id
                        pattern TEXT NOT NULL,     -- строка, ссылка или file_id (для показа файла)
                        added_by BIGINT,           -- user_id админа или владельца
                        created_at TIMESTAMP DEFAULT now()
                    );
                    """
                )

                # file_unique_id одинаков для одного файла в любых сообщениях — по нему идёт сравнение.
                # Колонка добавляется и в уже существующие базы.
                await conn.execute(
                    "ALTER TABLE banned_content ADD COLUMN IF NOT EXISTS file_unique_id TEXT;"
                )

                # Creating table banned_regex
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS banned_regex (
                        id BIGSERIAL PRIMARY KEY,
                        name TEXT NOT NULL,         -- короткое название правила (например "Telegram links")
                        description TEXT NOT NULL,  -- пояснение для админов
                        pattern TEXT NOT NULL UNIQUE,      -- сам regex
                        enabled BOOLEAN DEFAULT TRUE,
                        restrict BOOLEAN DEFAULT FALSE,    -- сразу ограничить пользователя (или просто удалить само сообщения)?
                        created_at TIMESTAMP DEFAULT now()
                    );
                    """
                )

        except exceptions.PostgresError as err:
            log.critical(f"[DB] Tables are not created, so the bot is stopped! Error - {err}")
            raise err
        else:
            log.info("[DB] All tables have been created in the database!")
