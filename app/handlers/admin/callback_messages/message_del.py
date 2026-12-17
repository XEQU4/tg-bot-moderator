import logging
import contextlib

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.db.methods.messages import delete_banned_content, get_banned_content_by_id
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.handlers.admin.callback_messages.clb_messages import clb_messages
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import MessageDel

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.startswith("message_del-main:"))
async def clb_message_del(query: CallbackQuery, state: FSMContext) -> None:
    log.info(
        "MessageDel | start deletion flow | owner/admin=%s | raw_query=%s",
        query.from_user.id, query.data
    )

    data = await state.get_data()
    cancel_messages = data.get("cancel_messages", [])

    rule_id = int(query.data.split(":")[1])

    try:
        rule_autor_id = (await get_banned_content_by_id(banned_msg_id=rule_id))['added_by']
    except Exception:
        log.warning(
            "MessageDel | deletion canceled | owner/admin=%s | rule not exists",
            query.from_user.id
        )
        return await query.answer(
            text="❌ Такого сообщения бана уже нет. Возможно, его недавно удалил другой админ."
        )

    log.debug("MessageDel | rule candidate | rule_id=%s | rule_autor_id=%s", rule_id, rule_autor_id)

    text = (
        f"🆔 ID сообщения бана: <code>{rule_id}</code>\n"
        f"🆔 TG ID автора: <code>{rule_autor_id}</code>\n\n"
        f"Действие: 🪑 <b>Ожидание удаления...</b>"
    )
    markup = await IKB.message_del_wait_menu(rule_id)

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    log.info("MessageDel | waiting confirmation | rule_id=%s | owner/admin=%s",
             rule_id, query.from_user.id)

    await state.set_state(MessageDel.confirm)
    await state.update_data(
        rule_autor_id=rule_autor_id,
        rule_id=rule_id,
        query_message_id_del_rule=msg.message_id
    )

    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)

    await state.update_data(cancel_messages=cancel_messages)
    return None


@router.callback_query(MessageDel.confirm, F.data.startswith('message_del-'))
async def clb_message_del_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    rule_id = int(query.data.split('-', 1)[1])
    rule_autor_id = data.get("rule_autor_id", "—")

    log.info(
        "MessageDel | confirm delete | rule_id=%s | owner/admin=%s",
        rule_id, query.from_user.id
    )

    for m_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(query.message.chat.id, m_id)

    log.debug(
        "MessageDel | cleanup UI messages | count=%s | rule_id=%s",
        len(cancel_messages), rule_id
    )

    await delete_banned_content(rule_id)
    log.info("MessageDel | rule removed from DB | rule_id=%s", rule_id)

    text = (
        f"🆔 ID сообщения бана: <code>{rule_id}</code>\n"
        f"🆔 TG ID автора: <code>{rule_autor_id}</code>\n\n"
        f"Действие: ✅ <b>Удалена</b>"
    )

    await query.message.answer(text=text)

    await state.clear()
    log.info(f"MessageDel | returning to messages list | removed_rule={rule_id} | owner/admin={query.from_user.id}")
    return await clb_messages(query, state)
