import contextlib
import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from datetime import datetime

from app.db.methods.regexes import get_all_regex_rules, set_regex_rule_enabled, set_regex_rule_restrict
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.keybords.admin_ikb import IKB
from app.utils.text import edit_text
from app.utils.sticker import del_sticker

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


def serialize_regexes(rows: list[dict]) -> list[dict]:
    """Convert datetime fields to string so Redis FSM can store JSON."""
    out = []
    for r in rows:
        new = dict(r)
        if isinstance(new.get("created_at"), datetime):
            new["created_at"] = new["created_at"].isoformat()
        out.append(new)
    return out


@router.callback_query(F.data.in_({'regexes'}) | F.data.startswith('regex_turn-') | F.data.startswith('regex_restrict-'))
async def clb_regexes(query_message: CallbackQuery | Message, state: FSMContext) -> None:
    user_id = query_message.from_user.id

    is_callback = isinstance(query_message, CallbackQuery)
    action = query_message.data if is_callback else None

    if is_callback:
        log.info(f"[HANDLER:regexes] user={user_id} action={action}")
    else:
        log.info(f"[HANDLER:regexes] user={user_id} text={query_message.text}")

    regexes = serialize_regexes(await get_all_regex_rules())
    data_val = query_message.data

    # переключение enabled
    if isinstance(query_message, CallbackQuery) and data_val.startswith("regex_turn-"):
        regex_id = data_val.split("-")[1]

        for r in regexes:
            if str(r["id"]) == regex_id:
                r["enabled"] = not r["enabled"]
                await set_regex_rule_enabled(r["id"], r["enabled"])

                log.info(
                    f"[HANDLER:regexes] toggle_enabled id={regex_id} new_state={r['enabled']}"
                )
                break

    # переключение restrict
    elif isinstance(query_message, CallbackQuery) and data_val.startswith("regex_restrict-"):
        regex_id = data_val.split("-")[1]

        for r in regexes:
            if str(r["id"]) == regex_id:
                r["restrict"] = not r["restrict"]
                await set_regex_rule_restrict(r["id"], r["restrict"])

                log.info(
                    f"[HANDLER:regexes] toggle_restrict id={regex_id} new_state={r['restrict']}"
                )
                break

    # сохранить новое состояние
    await state.update_data(regexes_list=regexes)
    log.debug(f"[HANDLER:regexes] regexes_list updated count={len(regexes)}")

    await bot.send_chat_action(user_id, 'typing')

    text = "Список регулярных выражений"
    markup = await IKB.regexes_menu(regexes=regexes)

    log.debug("[HANDLER:regexes] sending updated regexes list")

    await edit_text(query_message=query_message, text=text, markup=markup, handler='regexes')


@router.callback_query(F.data == 'back_to_regexes_menu')
async def clb_back_to_regexes_menu(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:back_to_regexes_menu] user={query.from_user.id}")

    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    log.debug(f"[HANDLER:back_to_regexes_menu] deleting {len(cancel_messages)} temp messages")

    for msg_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(chat_id=query.message.chat.id, message_id=msg_id)

    cancel_text = data.get('cancel_text')
    if cancel_text:
        log.debug("[HANDLER:back_to_regexes_menu] sending cancel_text")
        await bot.send_message(query.message.chat.id, cancel_text)

    await state.clear()
    log.debug("[HANDLER:back_to_regexes_menu] state cleared")

    await clb_regexes(query, state)


@router.callback_query(F.data.in_({'regexes_help'}))
async def clb_regexes_help(query: CallbackQuery, state: FSMContext) -> None:
    log.info(f"[HANDLER:regexes_help] user={query.from_user.id}")

    await del_sticker(query, state)

    text = (
        "Здесь у вас есть список всех регулярных выражений подключенных к боту. Включенные регулярки будут "
        "проверяться в текстах. Если сообщение не нарушает правила (ограничение пользователя по сообщениям), "
        "то они проверяются по включенным регуляркам. Вы можете также настроить каждую регулярку: сразу "
        "ограничить пользователя нажав на самую правую кнопку переведя в 🟢 (запретить во всех группах "
        "отправку сообщения) или просто удалить сообщение переведя в 🔴, если в тексте есть какой-нибудь паттерн. \n\n"
        "+ <b>Telegram links</b> – Блокировка ссылок вида t.me/...\nПаттерн: <code>t\\.me\\/[a-zA-Z0-9_]+</code>\n"
        "+ <b>HTTP links</b> – Любые http/https ссылки\nПаттерн: <code>https?://\\S+</code>\n"
        "+ <b>Email</b> – Email-адреса\nПаттерн: <code>[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}</code>\n"
        "+ <b>Phone numbers</b> – Номера телефонов (международные)\nПаттерн: <code>\\+?\\d{7,15}</code>\n"
        "+ <b>Crypto wallets</b> – Простейшие паттерны криптокошельков\nПаттерн: "
        "<code>(0x[a-fA-F0-9]{40})|(bc1[a-zA-HJ-NP-Z0-9]{25,39})|(T[a-zA-Z0-9]{33})</code>\n"
        "+ <b>Social links</b> – Ссылки на соцсети (insta, vk, fb, ok)\nПаттерн: "
        "<code>(instagram\\.com|vk\\.com|facebook\\.com|ok\\.ru)\\/[^\\s]+</code>"
    )
    markup = await IKB.back_to_clb_menu('regexes')

    await edit_text(query_message=query, text=text, markup=markup, handler='regexes')
