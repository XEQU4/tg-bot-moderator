import logging

from app.db.pool import db

log = logging.getLogger(__name__)


async def get_all_regex_rules() -> list[dict]:
    """
    Fetches all regex rules from the database, including disabled ones.
    Returns a list of rule dictionaries.
    """
    log.debug("[DB] Loading regex rules")
    pool = await db.get_pool()

    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM banned_regex ORDER BY id;"
            )
        rules = [dict(r) for r in rows]
        rules_names = [dict(r)['name'] for r in rules]

        log.debug(f"[DB] Loaded {len(rules)} regex rules | rules_names={rules_names}")
        return rules
    except Exception as e:
        log.exception(f"[DB] Failed to load regex rules: {e}")
        raise


async def get_enabled_regex_rules() -> list[dict]:
    """
    Fetches only enabled regex rules from the database.
    Returns a list of active rule dictionaries used for message filtering.
    """
    log.debug("[DB] Loading enabled regex rules")
    pool = await db.get_pool()

    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM banned_regex WHERE enabled = TRUE ORDER BY id;"
            )
        rules = [dict(r) for r in rows]
        rules_names = [dict(r)['name'] for r in rules]

        log.debug(f"[DB] Loaded {len(rules)} enabled regex rules | rules_names={rules_names}")
        return rules
    except Exception as e:
        log.exception(f"[DB] Failed to load enabled regex rules: {e}")
        raise


async def set_regex_rule_enabled(rule_id: int, enabled: bool) -> bool:
    """
    Updates the "enabled" state of a regex rule by its ID.
    Returns True if the rule was updated successfully, otherwise False.
    """
    log.info(f"[DB] Updating regex rule {rule_id}: enabled={enabled}")
    pool = await db.get_pool()

    try:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE banned_regex
                SET enabled = $2
                WHERE id = $1
                RETURNING id;
                """,
                rule_id, enabled
            )

        if row:
            log.info(f"[DB] Regex rule {rule_id} updated: enabled={enabled}")
            return True
        log.warning(f"[DB] Regex rule {rule_id} not found")
        return False
    except Exception as e:
        log.exception(f"[DB] Failed to update regex rule {rule_id}: {e}")
        raise


async def set_regex_rule_restrict(rule_id: int, restrict: bool) -> bool:
    """
    Updates the "restrict" flag of a regex rule by its ID.  
    Returns True if the rule was updated successfully, otherwise False.
    """
    log.info(f"[DB] Updating regex rule {rule_id}: restrict={restrict}")
    pool = await db.get_pool()

    try:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE banned_regex
                SET restrict = $2
                WHERE id = $1
                RETURNING id;
                """,
                rule_id, restrict
            )

        if row:
            log.info(f"[DB] Regex rule {rule_id} updated: restrict={restrict}")
            return True
        log.warning(f"[DB] Regex rule {rule_id} not found")
        return False
    except Exception as e:
        log.exception(f"[DB] Failed to update regex rule {rule_id}: {e}")
        raise
