import logging

from app.db.pool import db

log = logging.getLogger(__name__)


async def get_all_regex_rules() -> list[dict]:
    """
    Fetches all regex rules from the database, including disabled ones.
    Returns a list of rule dictionaries.
    """

    log.debug("[get_all_regex_rules] start")
    pool = await db.get_pool()
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM banned_regex ORDER BY id;")
        rules = [dict(r) for r in rows]
        log.debug(f"[get_all_regex_rules] loaded {len(rules)} rules")
        return rules
    except Exception as e:
        log.exception(f"[get_all_regex_rules] error: {e}")
        raise


async def get_enabled_regex_rules() -> list[dict]:
    """
    Fetches only enabled regex rules from the database.
    Returns a list of active rule dictionaries used for message filtering.
    """

    log.debug("[get_enabled_regex_rules] start")
    pool = await db.get_pool()
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM banned_regex WHERE enabled = TRUE ORDER BY id;"
            )
        rules = [dict(r) for r in rows]
        log.debug(f"[get_enabled_regex_rules] loaded {len(rules)} enabled rules")
        return rules
    except Exception as e:
        log.exception(f"[get_enabled_regex_rules] error: {e}")
        raise


async def set_regex_rule_enabled(rule_id: int, enabled: bool) -> bool:
    """
    Updates the "enabled" state of a regex rule by its ID.
    Returns True if the rule was updated successfully, otherwise False.
    """

    log.info(f"[set_regex_rule_enabled] set enabled={enabled} for rule_id={rule_id}")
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
            log.info(f"[set_regex_rule_enabled] updated rule_id={rule_id} enabled={enabled}")
            return True
        log.warning(f"[set_regex_rule_enabled] rule not found: rule_id={rule_id}")
        return False
    except Exception as e:
        log.exception(f"[set_regex_rule_enabled] error updating rule_id={rule_id}: {e}")
        raise


async def set_regex_rule_restrict(rule_id: int, restrict: bool) -> bool:
    """
    Updates the "restrict" flag of a regex rule by its ID.  
    Returns True if the rule was updated successfully, otherwise False.
    """

    log.info(f"[set_regex_rule_restrict] set restrict={restrict} for rule_id={rule_id}")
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
            log.info(f"[set_regex_rule_restrict] updated rule_id={rule_id} restrict={restrict}")
            return True
        log.warning(f"[set_regex_rule_restrict] rule not found: rule_id={rule_id}")
        return False
    except Exception as e:
        log.exception(f"[set_regex_rule_restrict] error updating rule_id={rule_id}: {e}")
        raise
