import logging
import contextlib

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.config import config
from app.db.methods.groups import del_group_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.handlers.admin.callback_groups.clb_groups import clb_groups
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import GroupDel

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.startswith("group_del-main:"))
async def clb_group_del(query: CallbackQuery, state: FSMContext) -> None:
    log.info(
        "GroupDel | start deletion flow | owner/admin=%s | raw_query=%s",
        query.from_user.id, query.data
    )

    data = await state.get_data()
    cancel_messages = data.get("cancel_messages", [])

    group_id = int(query.data.split(":")[1])

    try:
        group_title = (await bot.get_chat(chat_id=group_id)).title
    except Exception:
        group_title = "—"

    log.debug("GroupDel | group candidate | id=%s | title=%s", group_id, group_title)

    text = (
        f"📔 Название группы: {group_title}\n"
        f"🆔 TG Идентификатор: <code>{group_id}</code>\n\n"
        "Действие: 🪑 <b>Ожидание отключения...</b>"
    )
    markup = await IKB.group_del_wait_menu(group_id)

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    log.info("GroupDel | waiting confirmation | group_id=%s | owner/admin=%s",
             group_id, query.from_user.id)

    await state.set_state(GroupDel.confirm)
    await state.update_data(
        group_title=group_title,
        group_id=group_id,
        query_message_id_del_group=msg.message_id
    )

    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)

    await state.update_data(cancel_messages=cancel_messages)
    return None


@router.callback_query(GroupDel.confirm, F.data.startswith('group_del-'))
async def clb_group_del_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    group_id = int(query.data.split('-', 1)[1])
    group_title = data.get("group_title", "—")

    log.info(
        "GroupDel | confirm delete | group_id=%s | owner/admin=%s",
        group_id, query.from_user.id
    )

    for m_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(query.message.chat.id, m_id)

    log.debug(
        "GroupDel | cleanup UI messages | count=%s | group_id=%s",
        len(cancel_messages), group_id
    )

    await del_group_from_db(group_id)
    log.info("GroupDel | group removed from DB | group_id=%s", group_id)

    text = (
        f"📔 Название группы: {group_title}\n"
        f"🆔 TG Идентификатор: <code>{group_id}</code>\n\n"
        "Действие: ✅ <b>Отключена</b>"
    )

    await query.message.answer(text=text)

    with contextlib.suppress(ValueError):
        config.GROUPS.remove(group_id)
        log.debug(f"GroupDel | removed from config.GROUPS | group_id={group_id}")

    await state.clear()
    log.info(f"GroupDel | returning to groups list | removed_group={group_id} | owner/admin={query.from_user.id}")
    return await clb_groups(query, state)
