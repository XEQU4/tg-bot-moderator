import logging

from app.db.pool import db

log = logging.getLogger(__name__)


async def get_all_group_ids_from_db() -> list[int]:
    """
    Fetches all group IDs from the database.
    """

    log.debug("[get_all_group_ids] Start fetching group IDs")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT group_id FROM groups;")

    group_ids = [int(r["group_id"]) for r in rows]

    log.debug(
        f"[get_all_group_ids] Loaded {len(group_ids)} groups: {group_ids}"
    )
    return group_ids


async def add_group_to_db(group_id: int) -> int:
    """
    Inserts a new group into the database or returns an error if it fails.
    """

    log.info(f"[add_group] Attempting to add group_id={group_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO groups (group_id)
            VALUES ($1)
            RETURNING group_id;
            """,
            group_id,
        )

    if not row:
        log.error(
            f"[add_group] Insert failed for group_id={group_id}"
        )
        raise RuntimeError("Не удалось вставить запись в groups")

    inserted_id = int(row["group_id"])
    log.info(
        f"[add_group] Group successfully added: group_id={inserted_id}"
    )
    return inserted_id


async def del_group_from_db(group_id: int) -> bool:
    """
    Deletes a group from the database if it exists.
    """

    log.info(f"[del_group] Attempting to delete group_id={group_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "DELETE FROM groups WHERE group_id = $1 RETURNING group_id;",
            group_id,
        )

    if row:
        log.info(
            f"[del_group] Group deleted: group_id={group_id}"
        )
        return True

    log.warning(
        f"[del_group] Group not found, nothing deleted: group_id={group_id}"
    )
    return False
