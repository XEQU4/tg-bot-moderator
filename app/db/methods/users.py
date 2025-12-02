import logging

from app.db.pool import db

log = logging.getLogger(__name__)


async def get_all_banned_users_from_db() -> list[int]:
    """
    Fetches all users marked as banned in the database.
    """

    log.debug("[get_all_banned_users] Fetching all banned users")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT user_id FROM users WHERE status = 'banned' ORDER BY user_id DESC;"
        )

    user_ids = [int(r["user_id"]) for r in rows]

    log.debug(
        f"[get_all_banned_users] Loaded {len(user_ids)} banned users: {user_ids}"
    )
    return user_ids


async def ban_user_in_db(user_id: int) -> bool:
    """
    Sets the user status to banned. Admins and owners cannot be banned.
    """

    log.info(f"[ban_user] Attempting to ban user_id={user_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        # проверяем статус
        row = await conn.fetchrow(
            "SELECT status FROM users WHERE user_id = $1;",
            user_id
        )

        if row:
            status = row["status"]
            log.debug(f"[ban_user] Current status of user_id={user_id}: {status}")

            if status in ("admin", "owner"):
                log.warning(
                    f"[ban_user] Blocking prevented: user_id={user_id} is {status}"
                )
                return False

        # баним
        row = await conn.fetchrow(
            """
            INSERT INTO users (user_id, status)
            VALUES ($1, 'banned')
            ON CONFLICT (user_id) DO UPDATE
            SET status = 'banned'
            RETURNING user_id;
            """,
            user_id
        )

    log.info(f"[ban_user] User banned: user_id={row['user_id']}")
    return int(row["user_id"])


async def unban_user_from_db(user_id: int) -> bool:
    """
    Removes the banned status from the user if it exists.
    """

    log.info(f"[unban_user] Attempting to unban user_id={user_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            DELETE FROM users
            WHERE user_id = $1 AND status = 'banned'
            RETURNING user_id;
            """,
            user_id
        )

    if row:
        log.info(f"[unban_user] User unbanned: user_id={user_id}")
        return True

    log.warning(f"[unban_user] User is not banned or doesn't exist: user_id={user_id}")
    return False


async def is_user_banned(user_id: int) -> bool:
    """
    Checks whether the user is marked as banned.
    """

    log.debug(f"[is_banned] Checking ban status for user_id={user_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT status FROM users WHERE user_id = $1;",
            user_id
        )

    if not row:
        log.debug(f"[is_banned] User not found: user_id={user_id}")
        return False

    banned = row["status"] == "banned"
    log.debug(f"[is_banned] user_id={user_id} banned={banned}")

    return banned
