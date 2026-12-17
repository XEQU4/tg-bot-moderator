import logging
import re
from typing import Any

from aiogram.types import Message

from app.db.methods.regexes import get_enabled_regex_rules
from app.db.pool import db
from app.utils.check import check_message_type, extract_links, media_file_id

log = logging.getLogger(__name__)


async def add_banned_content(
    content_type: str,
    match_type: str,
    pattern: str,
    added_by: int,
    file_unique_id: str | None = None,
) -> int:
    """
    Add a new ban rule to the database.

    :param content_type: text | photo | video | sticker | gif | voice | document
    :param match_type: exact | substring | link | file_id
    :param pattern: text, link, or file_id (file_id is kept to show the file to admins)
    :param added_by: admin user_id who added the rule
    :param file_unique_id: stable file identifier used for matching media
    :return: id of the created rule
    """
    log.info(f"[DB] add rule | type={content_type} match={match_type} pattern={pattern}")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO banned_content (type, match_type, pattern, added_by, file_unique_id)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id;
            """,
            content_type, match_type, pattern, added_by, file_unique_id
        )

    rid = int(row["id"])
    log.info(f"[DB] rule added | id={rid}")
    return rid


async def delete_banned_content(rule_id: int) -> bool:
    """
    Delete a ban rule by its ID.

    :param rule_id: rule ID
    :return: True if deleted, False if rule does not exist
    """
    log.info(f"[DB] del rule | id={rule_id}")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "DELETE FROM banned_content WHERE id = $1 RETURNING id;",
            rule_id
        )

    if row:
        log.info(f"[DB] rule deleted | id={rule_id}")
        return True
    log.warning(f"[DB] rule not found | id={rule_id}")
    return False


async def get_all_banned_content() -> list[dict]:
    """
    :return: List of all banned content rules in full dict form:
             [{"id": ..., "type": ..., "match_type": ..., "pattern": ..., "added_by": ..., "created_at": ...}, ...]
    """
    log.debug("[DB] fetch all rules")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM banned_content ORDER BY id DESC;")

    log.debug(f"[DB] loaded {len(rows)} rules")
    return [dict(r) for r in rows]


async def get_banned_content_by_type(content_type: str) -> list[dict]:
    """
    :return: List of rules filtered by content type:
             [{"id": ..., "type": ..., "match_type": ..., "pattern": ..., "added_by": ..., "created_at": ...}, ...]
    """
    log.debug(f"[DB] fetch rules | type={content_type}")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM banned_content WHERE type = $1 ORDER BY created_at DESC;",
            content_type
        )

    log.debug(f"[DB] loaded {len(rows)} rules | type={content_type}")
    return [dict(r) for r in rows]


async def get_banned_content_by_id(banned_msg_id: str | int) -> dict | None:
    """
    :return: Rule by id. If no rule, return None:
             {"id": ..., "type": ..., "match_type": ..., "pattern": ..., "added_by": ..., "created_at": ...}
    """
    log.debug(f"[DB] fetch rule | id={banned_msg_id}")
    pool = await db.get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM banned_content WHERE id = $1;",
            banned_msg_id
        )

    if not row:
        log.warning(f"[DB] rule not found | id={banned_msg_id}")
        return None
    log.debug(f"[DB] rule loaded | id={banned_msg_id} | data={dict(row)}")
    return dict(row)


NOT_BANNED: dict[str, Any] = {"banned": False}


async def is_message_banned(message: Message) -> dict[str, Any]:
    """
    Check whether a message contains banned content.
    Returns:
    {
        "banned": bool,
        "id": int | None,
        "rule": str | None,
        "type": str | None,
        "description": str | None,
        "restrict": bool | None
    }
    """
    msg_type, description, file_unique_id = check_message_type(message)
    if msg_type is None:
        # Polls, contacts, locations, etc. are not checked.
        return NOT_BANNED

    text = (message.text or message.caption or "")[:4096]
    links = extract_links(message)

    # Text rules also apply to media captions.
    types = {msg_type, "any"}
    if text:
        types.add("text")

    log.debug(f"[DB][ban:check] start | type={msg_type}, len={len(text)}, file={file_unique_id}, links={len(links)}")

    pool = await db.get_pool()
    async with pool.acquire() as conn:
        rules = await conn.fetch(
            """
            SELECT id, match_type, pattern, file_unique_id
            FROM banned_content
            WHERE LOWER(type) = ANY($1::text[]);
            """,
            list(types)
        )

    log.debug(f"[DB][ban:check] loaded {len(rules)} custom rules for types={types}")

    def matches(rule) -> bool:
        match_type, pattern = rule["match_type"], rule["pattern"]
        if match_type == "exact":
            return bool(text) and text.strip() == pattern.strip()
        if match_type == "substring":
            return bool(text) and pattern.lower() in text.lower()
        if match_type == "link":
            return any(pattern in link for link in links)
        if match_type == "file_id":
            # Rules saved before file_unique_id was stored have only file_id.
            if rule["file_unique_id"]:
                return file_unique_id == rule["file_unique_id"]
            return media_file_id(message) == pattern
        return False

    suffixes = {
        "exact": " | Полное совпадение",
        "substring": " | Часть текста",
        "link": " | Ссылка внутри",
    }

    for rule in rules:
        if matches(rule):
            r_type = rule["match_type"]
            log.info(f"[DB][ban:match] {r_type} | rule_id={rule['id']} | pattern={rule['pattern']}")
            return {
                "banned": True,
                "id": rule["id"],
                "rule": rule["pattern"],
                "type": r_type,
                "description": description + suffixes.get(r_type, ""),
                "restrict": True,
            }

    if not text:
        return NOT_BANNED

    regex_rules = await get_enabled_regex_rules()
    log.debug(f"[DB][ban:check] regex_rules={len(regex_rules)}")

    for r in regex_rules:
        pattern = r["pattern"]
        try:
            if re.search(pattern, text, re.IGNORECASE):
                log.info(f"[DB][ban:match] regex | name={r['name']} | pattern={pattern}")
                return {
                    "banned": True,
                    "id": None,
                    "rule": pattern,
                    "type": "regex",
                    "description": r["description"],
                    "restrict": r["restrict"]
                }
        except re.error:
            log.error(f"[DB][ban:regex_error] invalid regex | pattern={pattern}")
            continue

    log.debug(f"[DB][ban:check] no_match | type={msg_type}, text_len={len(text)}, links={len(links)}")
    return NOT_BANNED
