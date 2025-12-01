import logging
import re

from aiogram.types import Message

from app.db.pool import db
from app.utils.check import check_message_type, extract_links

log = logging.getLogger(__name__)


async def add_banned_content(content_type: str, match_type: str, pattern: str, added_by: int) -> int:
    """
    Add a new ban rule to the database.

    :param content_type: text | photo | video | sticker | gif | voice | document
    :param match_type: exact | substring | link | file_id
    :param pattern: text, domain, or file_unique_id used for matching
    :param added_by: admin user_id who added the rule
    :return: id of the created rule
    """

    log.info(f"[add_banned_content] add rule | type={content_type} match={match_type} pattern={pattern}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO banned_content (type, match_type, pattern, added_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id;
            """,
            content_type, match_type, pattern, added_by
        )

    rid = int(row["id"])
    log.info(f"[add_banned_content] rule added | id={rid}")
    return rid


async def delete_banned_content(rule_id: int) -> bool:
    """
    Delete a ban rule by its ID.

    :param rule_id: rule ID
    :return: True if deleted, False if rule does not exist
    """

    log.info(f"[delete_banned_content] del rule | id={rule_id}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "DELETE FROM banned_content WHERE id = $1 RETURNING id;",
            rule_id
        )

    if row:
        log.info(f"[delete_banned_content] rule deleted | id={rule_id}")
        return True

    log.warning(f"[delete_banned_content] rule not found | id={rule_id}")
    return False


async def get_all_banned_content() -> list[dict]:
    """
    :return: List of all banned content rules in full dict form:
             [{"id": ..., "type": ..., "match_type": ..., "pattern": ..., "added_by": ..., "created_at": ...}, ...]
    """

    log.debug("[get_all_banned_content] fetch all rules")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM banned_content ORDER BY id DESC;")

    log.debug(f"[get_all_banned_content] loaded {len(rows)} rules")
    return [dict(r) for r in rows]


async def get_banned_content_by_type(content_type: str) -> list[dict]:
    """
    :return: List of rules filtered by content type:
             [{"id": ..., "type": ..., "match_type": ..., "pattern": ..., "added_by": ..., "created_at": ...}, ...]
    """

    log.debug(f"[get_banned_content_by_type] fetch rules | type={content_type}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM banned_content WHERE type = $1 ORDER BY created_at DESC;",
            content_type
        )

    log.debug(f"[get_banned_content_by_type] loaded {len(rows)} rules | type={content_type}")
    return [dict(r) for r in rows]


async def get_all_patterns() -> list[dict]:
    """
    :return: List of all global regex rules:
             [{"id": ..., "name": ..., "description": ..., "pattern": ..., "enabled": ..., "restrict": ..., "created_at": ...}, ...]
    """

    log.debug("[get_all_patterns] fetch regex rules")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM banned_regex ORDER BY created_at DESC;"
        )

    log.debug(f"[get_all_patterns] loaded {len(rows)} regex rules")
    return [dict(r) for r in rows]


async def is_banned(message: Message) -> dict:
    """
    Check whether a message contains banned content.
    Returns dict of the form:
    {
        "banned": True|False,
        "id": ...,
        "rule": ...,
        "type": ...,
        "description": ...,
        "restrict": True|False
    }
    """

    text = message.text or message.caption or ""
    text = text[:2000]
    links = extract_links(message)
    type_, description, file_id = check_message_type(message)

    log.debug(
        f"[is_banned] start | type={type_}, text_len={len(text)}, file_id={file_id}, links={links}"
    )

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        # кастомные правила
        rows = await conn.fetch(
            "SELECT match_type, pattern, id FROM banned_content WHERE LOWER(type) IN ($1, 'any');",
            type_
        )

        log.debug(
            f"[is_banned] custom_rules_loaded: {len(rows)} rules for type={type_}"
        )

        for row in rows:
            match_type, pattern, rid = row["match_type"], row["pattern"], row['id']

            if match_type == "exact" and text == pattern:
                log.info(
                    f"[is_banned] MATCH exact | rule_id={rid} | pattern='{pattern}' | text_match='{text}'"
                )
                return {
                    "banned": True,
                    "id": row['id'],
                    "rule": pattern,
                    "type": "exact",
                    "description": description + " | Полное совпадение",
                    "restrict": False
                }
            elif match_type == "substring" and pattern in text:
                log.info(
                    f"[is_banned] MATCH substring | rule_id={rid} | pattern='{pattern}' | text_part_found=True"
                )
                return {
                    "banned": True,
                    "id": row['id'],
                    "rule": pattern,
                    "type": "substring",
                    "description": description + " | Подстрока внутри",
                    "restrict": False
                }
            elif match_type == "link" and any(pattern in link for link in links):
                log.info(
                    f"[is_banned] MATCH link | rule_id={rid} | pattern='{pattern}' | matched_links={links}"
                )
                return {
                    "banned": True,
                    "id": row['id'],
                    "rule": pattern,
                    "type": "link",
                    "description": description + " | Ссылка внутри",
                    "restrict": False
                }
            elif match_type == "file_id" and file_id and file_id == pattern:
                log.info(
                    f"[is_banned] MATCH file_id | rule_id={rid} | pattern='{pattern}'"
                )
                return {
                    "banned": True,
                    "id": row['id'],
                    "rule": pattern,
                    "type": "file_id",
                    "description": description,
                    "restrict": False
                }

        # глобальные regex
        regex_rows = await conn.fetch(
            "SELECT pattern, description FROM banned_regex WHERE enabled = TRUE;"
        )

        log.debug(
            f"[is_banned] regex_rules_loaded: {len(regex_rows)}"
        )

        for row in regex_rows:
            regex_pattern = row["pattern"]
            name = row["name"]
            try:
                if re.search(row["pattern"], text, re.IGNORECASE):
                    log.info(
                        f"[is_banned] MATCH regex | name='{name}' | pattern='{regex_pattern}'"
                    )
                    return {
                        "banned": True,
                        "id": None,
                        "rule": row["pattern"],
                        "type": "regex",
                        "description": row["description"],
                        "restrict": row["restrict"]
                    }
            except re.error:
                log.error(
                    f"[is_banned] regex_error | name='{name}' | pattern='{regex_pattern}'"
                )
                continue

    log.debug(
        f"[is_banned] no_match | type={type_}, text_len={len(text)}, links_count={len(links)}"
    )
    return {
        "banned": False,
    }
