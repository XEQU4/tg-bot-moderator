import logging
import contextlib

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.db.methods.users import unban_user_from_db
from app.dispatcher import bot
from app.filters.chat_filters import IsOwnerOrAdmin
from app.handlers.admin.callback_users.clb_users import clb_users
from app.keyboards.admin_ikb import IKB
from app.utils.fsm import UserDel
from app.utils.user import unrestrict_user_in_groups

router = Router()
router.message.filter(IsOwnerOrAdmin())
router.callback_query.filter(IsOwnerOrAdmin())
log = logging.getLogger(__name__)


@router.callback_query(F.data.startswith("user_del-main:"))
async def clb_user_del(query: CallbackQuery, state: FSMContext) -> None:
    log.info(
        "UserDel | start deletion flow | owner/admin=%s | raw_query=%s",
        query.from_user.id, query.data
    )

    data = await state.get_data()
    cancel_messages = data.get("cancel_messages", [])

    user_id = int(query.data.split(":")[1])

    try:
        user_first_name = (await bot.get_chat(chat_id=user_id)).first_name
    except Exception:
        user_first_name = "—"

    log.debug("UserDel | user candidate | id=%s | name=%s", user_id, user_first_name)

    text = (
        f"👤 Имя пользователя: {user_first_name}\n"
        f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
        f"Действие: 🪑 <b>Ожидание разбана...</b>"
    )
    markup = await IKB.user_del_wait_menu(user_id)

    msg = await query.message.edit_text(text=text, reply_markup=markup)

    log.info("UserDel | waiting confirmation | user_id=%s | owner/admin=%s",
             user_id, query.from_user.id)

    await state.set_state(UserDel.confirm)
    await state.update_data(
        user_first_name=user_first_name,
        user_id=user_id,
        query_user_id_del_group=msg.message_id
    )

    if msg.message_id not in cancel_messages:
        cancel_messages.append(msg.message_id)

    await state.update_data(cancel_messages=cancel_messages)
    return None


@router.callback_query(UserDel.confirm, F.data.startswith('user_del-'))
async def clb_user_del_confirm(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    cancel_messages = data.get('cancel_messages', [])

    user_id = int(query.data.split('-', 1)[1])
    user_first_name = data.get("user_first_name", "—")

    log.info(
        "UserDel | confirm delete | user_id=%s | owner=%s",
        user_id, query.from_user.id
    )

    for m_id in cancel_messages:
        with contextlib.suppress(Exception):
            await bot.delete_message(query.message.chat.id, m_id)

    log.debug(
        "UserDel | cleanup UI messages | count=%s | user_id=%s",
        len(cancel_messages), user_id
    )

    await unban_user_from_db(user_id)
    log.info("UserDel | banned user removed from DB | user_id=%s", user_id)

    log.info("UserDel | starting unrestrict in groups | user_id=%s", user_id)
    report = await unrestrict_user_in_groups(user_id, bot)
    log.info("UserDel | unrestrict in groups completed | user_id=%s", user_id)

    await query.message.answer(report)

    text = (
        f"👤 Имя пользователя: {user_first_name}\n"
        f"🆔 TG Идентификатор: <code>{user_id}</code>\n\n"
        "Действие: ✅ <b>Разбанен</b>"
    )
    await query.message.answer(text=text)

    await state.clear()
    log.info(f"UserDel | returning to users list | removed_user={user_id} | owner/admin={query.from_user.id}")

    return await clb_users(query, state)
