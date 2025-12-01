import logging

log = logging.getLogger(__name__)


async def add_default_variables(config, db) -> None:
    owner_id = config.OWNER
    admin_ids = config.ADMINS
    group_ids = config.GROUPS
    default_regex_rules = config.DEFAULT_REGEX_RULES

    pool = await db.get_pool()

    async with pool.acquire() as conn:
        async with conn.transaction():
            records_users = await conn.fetch(
                """
                SELECT user_id 
                FROM users
                WHERE status IN ('admin','owner')
                """
            )
            records_users = [dict(record_user)['user_id'] for record_user in records_users]

            if not records_users:
                await conn.execute(
                    """
                    INSERT INTO users (
                        user_id, status
                    )
                    VALUES (
                        $1, $2
                    );
                    """,
                    owner_id, 'owner'
                )

                log.info(f"Добавлены данные Владельца проекта в базу данных: ID: {owner_id} | STATUS: 'owner'")

                for admin_id in admin_ids:
                    await conn.execute(
                        """
                        INSERT INTO users (
                            user_id, status
                        )
                        VALUES (
                            $1, $2
                        );
                        """,
                        admin_id, 'admin'
                    )

                    log.info(f"Добавлены данные Админа в базу данных: ID: {admin_id} | STATUS: 'admin'")

                for group_id in group_ids:
                    await conn.execute(
                        """
                        INSERT INTO groups (
                            group_id
                        )
                        VALUES (
                            $1
                        );
                        """,
                        group_id
                    )

                    log.info(f"Добавлены данные Группы в базу данных: ID: {group_id}")

            # Вставляем дефолтные правила, если их ещё нет
            for name, desc, pattern in default_regex_rules:
                await conn.execute(
                    """
                    INSERT INTO banned_regex (name, description, pattern)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (pattern) DO NOTHING
                    """,
                    name, desc, pattern
                )

            # Получаем и фиксируем текущих админов бота
            rows = await conn.fetch("SELECT user_id FROM users WHERE status = $1;", 'admin')
            admins_ids = [int(r['user_id']) for r in rows]
            config.ADMINS = admins_ids
