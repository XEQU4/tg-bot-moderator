import logging
from app.db.pool import db

log = logging.getLogger(__name__)


async def get_all_admin_ids_from_db() -> list[int]:
    """
    Return a list of all user IDs that currently have status 'admin'.
    """

    log.debug("[get_all_admin_ids_from_db] Fetching all admin user IDs")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT user_id FROM users WHERE status = $1;",
            "admin"
        )

    admin_ids = [int(r["user_id"]) for r in rows]

    log.debug(
        f"[get_all_admin_ids_from_db] Loaded {len(admin_ids)} admins: {admin_ids}"
    )
    return admin_ids


async def add_admin_to_db(user_id: int) -> int:
    """
    Set user as admin. Insert user if missing, otherwise update existing record.
    Returns the admin user ID.
    """

    log.info(f"[add_admin_to_db] Setting user_id={user_id} as admin")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO users (user_id, status)
            VALUES ($1, 'admin')
            ON CONFLICT (user_id) DO UPDATE
            SET status = 'admin'
            RETURNING user_id;
            """,
            user_id,
        )

    if not row:
        log.error(
            f"[add_admin_to_db] Failed to insert/update admin user: user_id={user_id}"
        )
        raise RuntimeError("Не удалось вставить запись в users")

    log.info(
        f"[add_admin_to_db] User is now admin: user_id={row['user_id']}"
    )
    return int(row["user_id"])


async def del_admin_from_db(user_id: int) -> bool:
    """
    Remove admin status from a user.
    Returns True if deletion occurred, False if user was not an admin.
    """

    log.info(f"[del_admin_from_db] Attempting to remove admin status: user_id={user_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            DELETE FROM users
            WHERE user_id = $1 AND status = 'admin'
            RETURNING user_id;
            """,
            user_id,
        )

    if row:
        log.info(
            f"[del_admin_from_db] Admin removed: user_id={user_id}"
        )
        return True

    log.warning(
        f"[del_admin_from_db] User not found or not admin: user_id={user_id}"
    )
    return False
